import time

from playwright.sync_api import sync_playwright
from urllib.parse import urljoin, urlparse

from datetime import datetime, timezone
import hashlib

from backend.database import save_post
from backend.collectors.change_detector import detect_content_change

def scrape_infinite_scroll(url, max_scrolls=5):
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
                print(f"Browser navigation failed. Retrying in {wait_seconds} seconds...")
                time.sleep(wait_seconds)

        page.wait_for_timeout(2000)

        previous_height = 0

        for _ in range(max_scrolls):
            current_height = page.evaluate(
                "document.body.scrollHeight"
            )

            if current_height == previous_height:
                break

            previous_height = current_height

            page.evaluate(
                "window.scrollTo(0, document.body.scrollHeight)"
            )

            page.wait_for_timeout(2000)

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


def save_infinite_scroll_website(url, topic, max_scrolls=5):
    result = scrape_infinite_scroll(url, max_scrolls)

    text = result.get("text", "").strip()

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content extracted from infinite-scroll pages.",
            "records_saved": 0
        }

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        print("Infinite-scroll content unchanged. Skipping storage.")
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



def save_paginated_website(url, topic, max_pages=5):
    result = scrape_paginated_website(url, max_pages)

    text = result.get("text", "").strip()

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content extracted from paginated pages.",
            "records_saved": 0
        }

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        print("Paginated content unchanged. Skipping storage.")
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


def scrape_paginated_website(url, max_pages=5):
    all_text = []
    all_links = []
    visited_urls = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        current_url = url

        for _ in range(max_pages):
            if current_url in visited_urls:
                break

            visited_urls.append(current_url)

            for attempt in range(3):
                try:
                    page.goto(
                        current_url,
                        wait_until="domcontentloaded",
                        timeout=30000
                    )
                    break

                except Exception:
                    if attempt == 2:
                        raise

                    wait_seconds = 2 ** (attempt + 1)
                    print(f"Browser navigation failed. Retrying in {wait_seconds} seconds...")
                    time.sleep(wait_seconds)

            page.wait_for_timeout(1500)

            text = page.locator("body").inner_text()
            all_text.append(" ".join(text.split()))

            links = page.locator("a[href]").evaluate_all(
                """elements => elements.map(element => element.href)"""
            )

            all_links.extend(links)

            next_button = page.locator("li.next a")

            if next_button.count() == 0:
                break

            current_url = next_button.first.get_attribute("href")

            if current_url:
                current_url = urljoin(page.url, current_url)
            else:
                break

        title = page.title()
        browser.close()

    combined_text = "\n".join(all_text)

    content_hash = hashlib.sha256(
        combined_text.encode("utf-8")
    ).hexdigest()

    return {
        "source_url": url,
        "title": title,
        "text": combined_text,
        "links": list(set(all_links)),
        "visited_pages": visited_urls,
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat()
    }