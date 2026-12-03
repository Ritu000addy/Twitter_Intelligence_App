import feedparser
import hashlib
from datetime import datetime, timezone
from backend.database import save_post

from urllib.parse import urlparse
from backend.collectors.file_extractor import bulk_extract_documents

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

    response_text = response.text.lower()

    restricted_phrases = [
        "access denied",
        "request blocked",
        "authentication required",
        "sign in to continue",
        "log in to continue",
        "verify you are human",
        "unusual traffic",
        "security challenge"
    ]

    matched_indicators = [
        phrase for phrase in restricted_phrases
        if phrase in response_text
    ]

    if matched_indicators:
        return {
            "status": "ACCESS_RESTRICTED",
            "message": "Feed access restriction detected.",
            "matched_indicators": matched_indicators,
            "records_saved": 0
        }

    if not feed.entries:
        if getattr(feed, "bozo", False):
            return {
                "status": "ERROR",
                "message": str(feed.bozo_exception),
                "records_saved": 0
            }

        return {
            "status": "NO_CONTENT",
            "message": "No feed entries found.",
            "records_saved": 0
        }

    records_saved = 0
    valid_entries = 0

    document_urls = []

    for entry in feed.entries:
        title = entry.get("title", "")
        summary = entry.get("summary", "")
        link = entry.get("link", "")

        for enclosure in entry.get("enclosures", []):
            enclosure_url = enclosure.get("href") or enclosure.get("url")

            if enclosure_url:
                document_urls.append(enclosure_url)

        for alternate_link in entry.get("links", []):
            href = alternate_link.get("href", "")
            link_type = alternate_link.get("type", "").lower()

            if link_type in (
                "application/pdf",
                "application/msword",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/vnd.ms-excel",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ):
                if href:
                    document_urls.append(href)

        if link and urlparse(link).path.lower().endswith(
            (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".txt")
        ):
            document_urls.append(link)

        if not link:
            continue

        text = f"{title}\n{summary}".strip()

        if not text:
            continue

        valid_entries += 1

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

        records_saved += save_post(post)

    document_results = bulk_extract_documents(
        list(dict.fromkeys(document_urls)),
        topic,
        max_documents=10
    )

    if valid_entries == 0:
        return {
            "status": "NO_CONTENT",
            "message": "No readable feed entries found.",
            "records_saved": 0
        }

    if records_saved == 0:
        return {
            "status": "UNCHANGED",
            "records_saved": 0,
            "documents": document_results
        }

    return {
        "status": "SUCCESS",
        "records_saved": records_saved,
        "entries_processed": valid_entries,
        "documents": document_results
    }