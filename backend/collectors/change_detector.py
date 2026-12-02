import hashlib
from backend.database import get_connection

def detect_content_change(url, new_text):
    if not new_text or not new_text.strip():
        raise ValueError("Empty website content cannot be processed.")
        
    normalized_text = " ".join(new_text.split())

    new_hash = hashlib.sha256(
        normalized_text.encode("utf-8")
    ).hexdigest()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT text
        FROM posts
        WHERE url = ?
        ORDER BY collected_at DESC
        LIMIT 1
    """, (url,))

    row = cursor.fetchone()
    conn.close()

    if row is None:
        return {
            "status": "NEW",
            "content_hash": new_hash
        }

    old_text = " ".join(row[0].split())

    old_hash = hashlib.sha256(
        old_text.encode("utf-8")
    ).hexdigest()

    if new_hash == old_hash:
        status = "UNCHANGED"
    else:
        status = "UPDATED"

    return {
        "status": status,
        "content_hash": new_hash
    }