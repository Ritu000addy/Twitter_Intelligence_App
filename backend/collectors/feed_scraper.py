import feedparser
import hashlib
from datetime import datetime, timezone
from backend.database import save_post

from backend.collectors.http_utils import fetch_with_retry
from backend.collectors.change_detector import detect_content_change

def scrape_feed(feed_url, topic):
    response = fetch_with_retry(
        feed_url,
        headers={
            "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
        },
        timeout=20
    )
    feed = feedparser.parse(response.content)

    collected_entries = []

    for entry in feed.entries:
        title = entry.get("title", "")
        summary = entry.get("summary", "")
        link = entry.get("link", "")

        if not link:
            continue

        text = f"{title}\n{summary}".strip()

        if not text:
            continue

        change = detect_content_change(link, text)

        if change["status"] == "UNCHANGED":
            continue

        post_id = hashlib.sha256(
            (link + change["content_hash"]).encode("utf-8")
        ).hexdigest()

        post = {
            "post_id": post_id,
            "topic": topic,
            "text": text,
            "author": entry.get("author"),
            "date": entry.get("published"),
            "url": link,
            "likes": 0,
            "reposts": 0,
            "replies": 0,
            "language": entry.get("language")
        }

        inserted = save_post(post)

        collected_entries.append({
            "title": title,
            "url": link,
            "inserted": inserted
        })

    return collected_entries