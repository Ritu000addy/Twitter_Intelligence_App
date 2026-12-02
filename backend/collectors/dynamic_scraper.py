import time

from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
import hashlib

from backend.database import save_post
from backend.collectors.change_detector import detect_content_change

def scrape_dynamic_website(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        page = browser.new_page()
        for attempt in range(3):
            try:
                page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=30000
                )
                break
            except Exception:
                if attempt == 2:
                    raise

                wait_seconds = 2 ** (attempt + 1)
                print(
                    f"Browser navigation failed. "
                    f"Retrying in {wait_seconds} seconds..."
                )
                time.sleep(wait_seconds)


        page.wait_for_timeout(3000)

        title = page.title()
        text = page.locator("body").inner_text()
        text = " ".join(text.split())

        links = page.locator("a[href]").evaluate_all(
            """elements => elements.map(element => element.href)"""
        )

        browser.close()

    content_hash = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()

    return {
        "source_url": url,
        "title": title,
        "text": text,
        "links": list(set(links)),
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat()
    }


def save_dynamic_website(url, topic):
    result = scrape_dynamic_website(url)

    text = result.get("text", "").strip()

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content extracted. The website may require login or restrict automated access.",
            "records_saved": 0
        }

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        return {
            "status": "UNCHANGED",
            "records_saved": 0
        }

    post_id = hashlib.sha256(
        (url + change["content_hash"]).encode("utf-8")
    ).hexdigest()

    post = {
        "post_id": post_id,
        "topic": topic,
        "text": text,
        "author": None,
        "date": result["collected_at"],
        "url": url,
        "likes": 0,
        "reposts": 0,
        "replies": 0,
        "language": None
    }

    inserted = save_post(post)

    return {
        "status": "SUCCESS",
        "records_saved": inserted,
        "content_length": len(text)
    }