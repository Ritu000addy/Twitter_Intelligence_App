from backend.database import (
    get_connection,
    initialize_source_registry_table,
    update_source_last_collected,
    update_source_collection_status,
)
from urllib.parse import urlparse

def add_source(
    source_name,
    source_url,
    source_type,
    collection_method,
    topic=None,
    interval_minutes=60,
    selector=None,
):
    allowed_methods = {
        "static",
        "dynamic",
        "feed",
        "sitemap",
        "pdf",
        "dom",
        "infinite_scroll",
        "pagination"
    }

    if collection_method not in allowed_methods:
        raise ValueError(
            f"Unsupported collection method: {collection_method}"
        )

    parsed_url = urlparse(source_url)

    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        raise ValueError("Please provide a valid HTTP or HTTPS URL.")

    if collection_method == "dom" and not selector:
        raise ValueError(
            "A CSS selector is required for DOM monitoring."
        )

    if not isinstance(interval_minutes, int) or interval_minutes <= 0:
        raise ValueError(
            "Collection interval must be a positive integer."
        )

    initialize_source_registry_table()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO source_registry
        (
            source_name,
            source_url,
            source_type,
            collection_method,
            topic,
            interval_minutes,
            selector
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        source_name,
        source_url,
        source_type,
        collection_method,
        topic,
        interval_minutes,
        selector
    ))

    inserted = cursor.rowcount

    conn.commit()
    conn.close()

    return inserted


def get_sources(active_only=False):
    initialize_source_registry_table()

    conn = get_connection()
    cursor = conn.cursor()

    if active_only:
        cursor.execute("""
            SELECT * FROM source_registry
            WHERE is_active = 1
            ORDER BY created_at DESC
        """)
    else:
        cursor.execute("""
            SELECT * FROM source_registry
            ORDER BY created_at DESC
        """)

    columns = [column[0] for column in cursor.description]
    sources = [
        dict(zip(columns, row))
        for row in cursor.fetchall()
    ]

    conn.close()

    return sources


def set_source_status(source_id, is_active):
    initialize_source_registry_table()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE source_registry
        SET is_active = ?
        WHERE source_id = ?
    """, (
        1 if is_active else 0,
        source_id
    ))

    updated = cursor.rowcount

    conn.commit()
    conn.close()

    return updated


def delete_source(source_id):
    initialize_source_registry_table()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM source_registry
        WHERE source_id = ?
    """, (source_id,))

    deleted = cursor.rowcount

    conn.commit()
    conn.close()

    return deleted


def run_active_sources():
    from backend.collectors.collector_runner import run_source

    sources = get_sources(active_only=True)

    results = []

    for source in sources:
        try:
            result = run_source(source)
            update_source_collection_status(
                source["source_id"],
                "SUCCESS"
            )

            results.append({
                "source_id": source["source_id"],
                "source_name": source["source_name"],
                "status": "SUCCESS",
                "result": result
            })

        except Exception as error:

            update_source_collection_status(
                source["source_id"],
                "FAILED",
                str(error)
            )
            
            results.append({
                "source_id": source["source_id"],
                "source_name": source["source_name"],
                "status": "FAILED",
                "error": str(error)
            })

    return results


def run_source_by_id(source_id):
    from backend.collectors.collector_runner import run_source

    sources = get_sources(active_only=True)

    source = next(
        (item for item in sources if item["source_id"] == source_id),
        None
    )

    if source is None:
        raise ValueError("Source not found or inactive.")

    try:
        result = run_source(source)

        if isinstance(result, dict):
            result_status = result.get("status", "").upper()

            if result_status == "ACCESS_RESTRICTED":
                status = "ACCESS_RESTRICTED"
                error = result.get(
                    "message",
                    "Login or access restriction detected."
                )

            elif result_status in ("ERROR", "FAILED", "NO_CONTENT"):
                status = "FAILED"
                error = result.get(
                    "message",
                    result.get("error", "Collection failed.")
                )

            elif result_status in ("SUCCESS", "UNCHANGED"):
                status = result_status
                error = None

            else:
                status = "FAILED"
                error = "Collector returned an unrecognized result."

        else:
            status = "FAILED"
            error = "Collector returned an invalid result format."

        update_source_collection_status(
            source_id, status, error
        )

        response = {
            "source_id": source_id,
            "source_name": source["source_name"],
            "status": status,
            "result": result
        }

        if error:
            response["error"] = error

        return response

    except Exception as e:
        update_source_collection_status(
            source_id,
            "FAILED",
            str(e)
        )
    
        return {
            "source_id": source_id,
            "source_name": source["source_name"],
            "status": "FAILED",
            "error": str(e)
        }