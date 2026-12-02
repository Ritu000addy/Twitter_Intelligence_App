import time
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
import hashlib

from backend.database import save_post
from backend.collectors.change_detector import detect_content_change

def monitor_dom_element(url, selector):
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

        page.wait_for_timeout(2000)

        elements = page.locator(selector)

        content = []

        for i in range(elements.count()):
            text = elements.nth(i).inner_text()
            content.append(text.strip())

        browser.close()

    combined_text = "\n".join(content)

    content_hash = hashlib.sha256(
        combined_text.encode("utf-8")
    ).hexdigest()

    return {
        "source_url": url,
        "selector": selector,
        "content": combined_text,
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat()
    }


def save_dom_monitor(url, selector, topic):
    result = monitor_dom_element(url, selector)

    content = result.get("content", "").strip()

    if not content:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content found for the specified CSS selector.",
            "records_saved": 0
        }

    # Track each CSS selector independently
    monitor_key = f"{url}#dom-selector={selector}"

    change = detect_content_change(
        monitor_key,
        content
    )

    if change["status"] == "UNCHANGED":
        print("DOM content unchanged. Skipping storage.")
        return {
            "status": "UNCHANGED",
            "records_saved": 0
        }

    post_id = hashlib.sha256(
        (monitor_key + change["content_hash"]).encode("utf-8")
    ).hexdigest()

    post = {
        "post_id": post_id,
        "topic": topic,
        "text": content,
        "author": None,
        "date": result["collected_at"],
        "url": monitor_key,
        "likes": 0,
        "reposts": 0,
        "replies": 0,
        "language": None
    }

    inserted = save_post(post)

    return {
        "status": "SUCCESS",
        "records_saved": inserted,
        "content_length": len(content)
    }