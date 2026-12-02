import os
import sys
import tempfile
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import backend.database as database
from backend.collectors.change_detector import detect_content_change

# Create an isolated temporary database
temp_db = tempfile.NamedTemporaryFile(
    suffix=".db",
    delete=False
)
temp_db.close()

database.DB_NAME = temp_db.name

# Create the posts table in the temporary database
conn = sqlite3.connect(database.DB_NAME)
conn.execute("""
    CREATE TABLE posts (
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
conn.commit()
conn.close()

try:
    url = "https://example.com/test-feed-entry"

    # Test 1: New content
    result1 = detect_content_change(url, "Test title\nTest summary")
    print("NEW TEST:", result1["status"])

    # Store first version
    database.save_post({
        "post_id": result1["content_hash"],
        "topic": "Test",
        "text": "Test title\nTest summary",
        "url": url
    })

    # Test 2: Unchanged content
    result2 = detect_content_change(url, "Test title\nTest summary")
    print("UNCHANGED TEST:", result2["status"])

    # Test 3: Updated content
    result3 = detect_content_change(url, "Test title\nUpdated summary")
    print("UPDATED TEST:", result3["status"])

finally:
    os.remove(temp_db.name)