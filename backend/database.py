import json
import sqlite3

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_NAME = os.path.join(BASE_DIR, "data", "twitter_intelligence.db")


def get_connection():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            post_id TEXT PRIMARY KEY,
            topic TEXT NOT NULL,
            text TEXT NOT NULL,
            author TEXT,
            date TEXT,
            url TEXT,
            likes INTEGER DEFAULT 0,
            reposts INTEGER DEFAULT 0,
            replies INTEGER DEFAULT 0,
            language TEXT,
            collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    initialize_ai_settings_table()

    conn.commit()
    conn.close()
    
    initialize_analysis_table()
    initialize_claim_tables()


def initialize_ai_settings_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ai_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        )
    """)

    conn.commit()
    conn.close()


def save_ai_setting(key, value):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO ai_settings (setting_key, setting_value)
        VALUES (?, ?)
        ON CONFLICT(setting_key)
        DO UPDATE SET setting_value = excluded.setting_value
    """, (key, value))

    conn.commit()
    conn.close()


def get_ai_setting(key):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT setting_value
        FROM ai_settings
        WHERE setting_key = ?
    """, (key,))

    row = cursor.fetchone()
    conn.close()

    return row[0] if row else None


def save_post(post):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO posts
        (post_id, topic, text, author, date, url,
         likes, reposts, replies, language)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        post["post_id"],
        post["topic"],
        post["text"],
        post.get("author"),
        post.get("date"),
        post.get("url"),
        post.get("likes", 0),
        post.get("reposts", 0),
        post.get("replies", 0),
        post.get("language")
    ))

    inserted = cursor.rowcount
    conn.commit()
    conn.close()

    return inserted


def get_posts(topic=None):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    if topic:
        cursor.execute(
            "SELECT * FROM posts WHERE topic LIKE ? ORDER BY date DESC",
            (f"%{topic}%",)
        )
    else:
        cursor.execute("SELECT * FROM posts ORDER BY date DESC")

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return results


def initialize_analysis_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_analyses (
            post_id TEXT PRIMARY KEY,
            text_hash TEXT NOT NULL,
            model TEXT NOT NULL,
            result_json TEXT NOT NULL,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(post_id)
        )
    """)

    conn.commit()
    conn.close()


def get_cached_analysis(post_id, text_hash):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT result_json FROM post_analyses
        WHERE post_id = ? AND text_hash = ?
    """, (post_id, text_hash))

    row = cursor.fetchone()
    conn.close()

    return row[0] if row else None


def save_analysis(post_id, text_hash, model, result_json):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR REPLACE INTO post_analyses
        (post_id, text_hash, model, result_json)
        VALUES (?, ?, ?, ?)
    """, (post_id, text_hash, model, result_json))

    conn.commit()
    conn.close()


def initialize_claim_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS claim_groups (
            group_id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            claim_title TEXT,
            claim_summary TEXT,
            earliest_post_date TEXT,
            total_posts INTEGER DEFAULT 0,
            total_authors INTEGER DEFAULT 0,
            total_languages INTEGER DEFAULT 0,
            total_engagement INTEGER DEFAULT 0,
            risk_level TEXT,
            human_verification_required INTEGER DEFAULT 1
        )
    """)

    columns = [
        row[1] for row in cursor.execute(
            "PRAGMA table_info(claim_groups)"
        ).fetchall()
    ]

    if "risk_explanation" not in columns:
        cursor.execute(
            "ALTER TABLE claim_groups ADD COLUMN risk_explanation TEXT"
        )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_claim_groups (
            post_id TEXT PRIMARY KEY,
            group_id INTEGER NOT NULL,
            similarity_score REAL,
            FOREIGN KEY (post_id) REFERENCES posts(post_id),
            FOREIGN KEY (group_id) REFERENCES claim_groups(group_id)
        )
    """)

    conn.commit()
    conn.close()



def get_claim_groups():
    conn = get_connection()
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM claim_groups
        ORDER BY total_posts DESC
    """)

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return results


def get_group_posts(group_id):
    conn = get_connection()
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.*, pcg.similarity_score, a.result_json
        FROM posts p
        JOIN post_claim_groups pcg
            ON p.post_id = pcg.post_id
        JOIN post_analyses a
            ON p.post_id = a.post_id
        WHERE pcg.group_id = ?
        ORDER BY p.date ASC
    """, (group_id,))

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return results


def initialize_source_registry_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS source_registry (
            source_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_name TEXT NOT NULL,
            source_url TEXT NOT NULL,
            source_type TEXT NOT NULL,
            collection_method TEXT NOT NULL,
            topic TEXT,
            interval_minutes INTEGER DEFAULT 60,
            is_active INTEGER DEFAULT 1,
            last_collected_at TIMESTAMP,
            selector TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source_url, collection_method)
        )
    """)

    cursor.execute("PRAGMA table_info(source_registry)")
    columns = [column[1] for column in cursor.fetchall()]

    if "selector" not in columns:
        cursor.execute("""
            ALTER TABLE source_registry
            ADD COLUMN selector TEXT
        """)

    if "last_status" not in columns:
        cursor.execute("""
            ALTER TABLE source_registry
            ADD COLUMN last_status TEXT
        """)

    if "last_error" not in columns:
        cursor.execute("""
            ALTER TABLE source_registry
            ADD COLUMN last_error TEXT
        """)

    if "last_attempt_at" not in columns:
        cursor.execute("""
            ALTER TABLE source_registry
            ADD COLUMN last_attempt_at TIMESTAMP
        """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully!")


def update_source_last_collected(source_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE source_registry
        SET last_collected_at = CURRENT_TIMESTAMP
        WHERE source_id = ?
    """, (source_id,))

    conn.commit()
    conn.close()


def update_source_collection_status(source_id, status, error=None):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE source_registry
        SET last_attempt_at = CURRENT_TIMESTAMP,
            last_status = ?,
            last_error = ?,
            last_collected_at = CASE
                WHEN ? = 'SUCCESS' THEN CURRENT_TIMESTAMP
                ELSE last_collected_at
            END
        WHERE source_id = ?
    """, (status, error, status, source_id))

    conn.commit()
    conn.close()


def initialize_extracted_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS extracted_tables (
            table_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_url TEXT NOT NULL,
            table_index INTEGER NOT NULL,
            rows_json TEXT NOT NULL,
            extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source_url, table_index)
        )
    """)

    conn.commit()
    conn.close()


def save_extracted_tables(source_url, tables):
    import json

    conn = get_connection()
    cursor = conn.cursor()

    for table in tables:
        cursor.execute("""
            INSERT INTO extracted_tables
            (source_url, table_index, rows_json)
            VALUES (?, ?, ?)
            ON CONFLICT(source_url, table_index)
            DO UPDATE SET
                rows_json = excluded.rows_json,
                extracted_at = CURRENT_TIMESTAMP
        """, (
            source_url,
            table["table_index"],
            json.dumps(table["rows"], ensure_ascii=False)
        ))

    conn.commit()
    conn.close()

    return len(tables)


def initialize_structured_data_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS extracted_structured_data (
            data_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_url TEXT NOT NULL,
            data_type TEXT NOT NULL,
            data_json TEXT NOT NULL,
            extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source_url, data_type, data_json)
        )
    """)

    conn.commit()
    conn.close()


def save_structured_data(source_url, structured_data, embedded_json=None):
    conn = get_connection()
    cursor = conn.cursor()

    inserted = 0

    try:
        records = []

        for item in structured_data or []:
            records.append(("JSON-LD", item))

        for item in embedded_json or []:
            records.append(("EMBEDDED_JSON", item))

        for data_type, item in records:
            cursor.execute("""
                INSERT OR IGNORE INTO extracted_structured_data
                (source_url, data_type, data_json)
                VALUES (?, ?, ?)
            """, (
                source_url,
                data_type,
                json.dumps(item, ensure_ascii=False)
            ))

            inserted = cursor.rowcount if records else 0

        conn.commit()

    finally:
        conn.close()

    return len(records)


def get_source_reliability():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            source_id,
            source_name,
            source_url,
            last_status,
            last_error,
            last_attempt_at,
            last_collected_at
        FROM source_registry
        ORDER BY source_name
    """)

    sources = [dict(row) for row in cursor.fetchall()]
    conn.close()

    for source in sources:
        status = (source.get("last_status") or "").upper()

        if status in ("SUCCESS", "UNCHANGED"):
            source["reliability"] = "Healthy"

        elif status == "ACCESS_RESTRICTED":
            source["reliability"] = "Restricted"

        elif status in ("ERROR", "FAILED", "NO_CONTENT"):
            source["reliability"] = "Needs Attention"
            
        else:
            source["reliability"] = "Not Yet Assessed"

    return sources