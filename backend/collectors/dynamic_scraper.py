import time
import json
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
import hashlib

from backend.database import save_post, save_extracted_tables, initialize_extracted_tables, initialize_structured_data_table, save_structured_data
from backend.collectors.change_detector import detect_content_change
from backend.collectors.file_extractor import bulk_extract_documents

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
                    browser.close()
                    raise

                wait_seconds = 2 ** (attempt + 1)
                print(
                    f"Browser navigation failed. "
                    f"Retrying in {wait_seconds} seconds..."
                )
                time.sleep(wait_seconds)


        page.wait_for_timeout(3000)

        title = page.title()

        # Extract dynamically rendered JSON-LD
        structured_data = []

        for script in page.locator(
            'script[type="application/ld+json"]'
        ).all():
            raw_json = script.text_content()

            if raw_json:
                try:
                    structured_data.append(json.loads(raw_json))
                except (json.JSONDecodeError, TypeError):
                    continue

        # Extract dynamically rendered embedded JSON
        embedded_json = []

        for script in page.locator(
            'script[type="application/json"]'
        ).all():
            raw_json = script.text_content()

            if raw_json:
                try:
                    embedded_json.append(json.loads(raw_json))
                except (json.JSONDecodeError, TypeError):
                    continue

        text = page.locator("body").inner_text()
        text = " ".join(text.split())

        # Extract dynamically rendered HTML tables
        tables = page.locator("table").evaluate_all("""
            elements => elements.map((table, index) => ({
                table_index: index + 1,
                rows: Array.from(table.querySelectorAll("tr"))
                    .map(row => Array.from(
                        row.querySelectorAll("th, td")
                    ).map(cell => cell.innerText.trim()))
                    .filter(row => row.length > 0)
            }))
        """)

        tables = [
            table for table in tables
            if table["rows"]
        ]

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

        # Generic authentication detection
        has_password_field = (
            page.locator('input[type="password"]').count() > 0
        )

        has_login_form = page.locator(
            'form:has(input[type="password"])'
        ).count() > 0

        captcha_selectors = [
            'iframe[src*="captcha"]',
            '[class*="captcha"]',
            '[id*="captcha"]',
            '[class*="recaptcha"]',
            '[id*="recaptcha"]',
            'iframe[src*="challenge"]'
        ]

        has_captcha = any(
            page.locator(selector).count() > 0
            for selector in captcha_selectors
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
        "documents": list(set(documents)),
        "tables": tables,
        "structured_data": structured_data,
        "embedded_json": embedded_json,
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "has_password_field": has_password_field,
        "has_login_form": has_login_form,
        "has_captcha": has_captcha
    }


def save_dynamic_website(url, topic):
    result = scrape_dynamic_website(url)

    initialize_extracted_tables()
    save_extracted_tables(url, result.get("tables", []))

    initialize_structured_data_table()

    save_structured_data(
        url,
        result.get("structured_data", []),
        result.get("embedded_json", [])
    )

    text = result.get("text", "").strip()
    title = result.get("title", "").strip()

    if not text or len(text) < 100:
        return {
            "status": "NO_CONTENT",
            "message": "Insufficient readable content extracted.",
            "records_saved": 0
        }

    page_content = (title + " " + text[:5000]).lower()

    restricted_phrases = [
        "sign in to continue",
        "log in to continue",
        "login to continue",
        "access denied",
        "request blocked",
        "verify you are human",
        "unusual traffic",
        "security challenge",
        "captcha",
        "enable javascript and cookies to continue",
        "forgot password",
        "password reset",
        "authentication required"
    ]

    matched_phrases = [
        phrase for phrase in restricted_phrases
        if phrase in page_content
    ]

    matched_indicators = []

    if result.get("has_login_form"):
        matched_indicators.append("LOGIN_FORM")

    if result.get("has_password_field"):
        matched_indicators.append("PASSWORD_FIELD")

    if result.get("has_captcha"):
        matched_indicators.append("CAPTCHA_ELEMENT")

    matched_indicators.extend(matched_phrases)

    if matched_indicators:
        return {
            "status": "ACCESS_RESTRICTED",
            "message": "Authentication or access-restriction page detected.",
            "matched_indicators": list(set(matched_indicators)),
            "records_saved": 0
        }

    document_results = bulk_extract_documents(
        result.get("documents", []),
        topic,
        max_documents=10
    )

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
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