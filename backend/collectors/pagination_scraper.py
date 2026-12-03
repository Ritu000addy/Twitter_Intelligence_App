import time

from playwright.sync_api import sync_playwright
from urllib.parse import urljoin, urlparse

from datetime import datetime, timezone
import hashlib

from backend.database import save_post
from backend.collectors.change_detector import detect_content_change
from backend.collectors.file_extractor import bulk_extract_documents

def detect_page_restrictions(page):
    text = page.locator("body").inner_text().lower()

    indicators = []

    if page.locator('input[type="password"]').count() > 0:
        indicators.append("PASSWORD_FIELD")

    if page.locator(
        'form:has(input[type="password"])'
    ).count() > 0:
        indicators.append("LOGIN_FORM")

    captcha_selectors = [
        'iframe[src*="captcha"]',
        '[class*="captcha"]',
        '[id*="captcha"]',
        '[class*="recaptcha"]',
        '[id*="recaptcha"]',
        'iframe[src*="challenge"]'
    ]

    for selector in captcha_selectors:
        if page.locator(selector).count() > 0:
            indicators.append("CAPTCHA_ELEMENT")
            break

    restricted_phrases = [
        "sign in to continue",
        "log in to continue",
        "login to continue",
        "access denied",
        "request blocked",
        "verify you are human",
        "unusual traffic",
        "security challenge",
        "forgot password",
        "password reset",
        "authentication required",
        "enable javascript and cookies to continue"
    ]

    for phrase in restricted_phrases:
        if phrase in text:
            indicators.append(phrase)

    return list(set(indicators))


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

        document_extensions = (
            ".pdf", ".doc", ".docx", ".xls", ".xlsx",
            ".ppt", ".pptx", ".odt", ".ods", ".txt"
        )

        documents = [
            link for link in links
            if urlparse(link).path.lower().endswith(document_extensions)
        ]

        access_indicators = detect_page_restrictions(page)

        browser.close()

    content_hash = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()

    return {
        "source_url": url,
        "title": title,
        "text": text,
        "links": list(set(links)),
        "documents": list(set(documents)),
        "access_indicators": access_indicators,
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat()
    }


def save_infinite_scroll_website(url, topic, max_scrolls=5):
    result = scrape_infinite_scroll(url, max_scrolls)

    text = result.get("text", "").strip()

    access_indicators = result.get("access_indicators", [])

    if access_indicators:
        return {
            "status": "ACCESS_RESTRICTED",
            "message": "Authentication or access-restriction page detected.",
            "matched_indicators": access_indicators,
            "records_saved": 0
        }    

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content extracted from infinite-scroll pages.",
            "records_saved": 0
        }

    document_results = bulk_extract_documents(
        result.get("documents", []),
        topic,
        max_documents=10
    )

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        print("Infinite-scroll content unchanged. Skipping storage.")
        return {
            "status": "UNCHANGED",
            "records_saved": 0,
            "documents": document_results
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
        "content_length": len(text),
        "documents": document_results
    }



def save_paginated_website(url, topic, max_pages=5):
    result = scrape_paginated_website(url, max_pages)

    text = result.get("text", "").strip()

    access_indicators = result.get("access_indicators", [])

    if access_indicators:
        return {
        "status": "ACCESS_RESTRICTED",
        "message": "Authentication or access-restriction page detected.",
        "matched_indicators": access_indicators,
        "records_saved": 0
    }

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content extracted from paginated pages.",
            "records_saved": 0
        }

    document_results = bulk_extract_documents(
        result.get("documents", []),
        topic,
        max_documents=10
    )

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        print("Paginated content unchanged. Skipping storage.")
        return {
            "status": "UNCHANGED",
            "records_saved": 0,
            "documents": document_results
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
        "content_length": len(text),
        "documents": document_results
    }


def scrape_paginated_website(url, max_pages=5):
    all_text = []
    all_links = []
    visited_urls = []
    access_indicators = []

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
            page_indicators = detect_page_restrictions(page)

            if page_indicators:
                access_indicators.extend(page_indicators)
                break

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

    document_extensions = (
        ".pdf", ".doc", ".docx", ".xls", ".xlsx",
        ".ppt", ".pptx", ".odt", ".ods", ".txt"
    )

    documents = [
        link for link in all_links
        if urlparse(link).path.lower().endswith(document_extensions)
    ]

    content_hash = hashlib.sha256(
        combined_text.encode("utf-8")
    ).hexdigest()

    return {
        "source_url": url,
        "title": title,
        "text": combined_text,
        "links": list(set(all_links)),  
        "documents": list(set(documents)),      
        "visited_pages": visited_urls,
        "access_indicators": list(set(access_indicators)),
        "content_hash": content_hash,        
        "collected_at": datetime.now(timezone.utc).isoformat()
    }