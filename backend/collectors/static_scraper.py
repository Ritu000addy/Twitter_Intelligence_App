
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone
import hashlib

from backend.database import save_post, save_extracted_tables, initialize_extracted_tables, initialize_structured_data_table, save_structured_data

from backend.collectors.change_detector import detect_content_change
from backend.collectors.http_utils import fetch_with_retry
from backend.collectors.file_extractor import bulk_extract_documents

HEADERS = {
    "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
}


def detect_static_restrictions(soup, text):
    indicators = []

    if soup.find("input", {"type": "password"}):
        indicators.append("PASSWORD_FIELD")

    if soup.find("form", attrs={"action": True}) and soup.find(
        "input", {"type": "password"}
    ):
        indicators.append("LOGIN_FORM")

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

    page_content = text.lower()

    for phrase in restricted_phrases:
        if phrase in page_content:
            indicators.append(phrase)

    return list(set(indicators))


def scrape_website(url):
    response = fetch_with_retry(
        url,
        headers=HEADERS,
        timeout=20
    )

    soup = BeautifulSoup(response.text, "html.parser")

    # Extract JSON-LD structured data
    structured_data = []

    for script in soup.find_all(
        "script",
        attrs={"type": "application/ld+json"}
    ):

        raw_json = script.string or script.get_text()

        if raw_json:
            try:
                import json
                structured_data.append(json.loads(raw_json))
            except (json.JSONDecodeError, TypeError):
                continue

    # Extract type information from nested JSON-LD graphs
    structured_types = []

    for item in structured_data:
        if not isinstance(item, dict):
            continue

        item_type = item.get("@type")

        if item_type:
            structured_types.append(item_type)

        graph = item.get("@graph", [])

        if isinstance(graph, list):
            for node in graph:
                if isinstance(node, dict) and node.get("@type"):
                    structured_types.append(node["@type"])

    # Extract embedded JSON from script tags
    embedded_json = []

    for script in soup.find_all("script"):
        script_type = script.get("type", "").lower()

        if script_type == "application/json":
            raw_json = script.string or script.get_text()

            if raw_json:
                try:
                    import json
                    parsed_json = json.loads(raw_json)

                    if parsed_json not in embedded_json:
                        embedded_json.append(parsed_json)

                except (json.JSONDecodeError, TypeError):
                    continue

    # Extract HTML tables
    tables = []

    for table_index, table in enumerate(soup.find_all("table"), start=1):
        rows = []

        for row in table.find_all("tr"):
            cells = row.find_all(["th", "td"])
            row_data = [
                cell.get_text(" ", strip=True)
                for cell in cells
            ]
            if row_data:
                rows.append(row_data)

        if rows:
            tables.append({
                "table_index": table_index,
                "rows": rows
            })

    # Remove unnecessary elements
    for element in soup([
    "script", "style", "nav", "footer", "header",
    "aside"
    ]):
        element.decompose()

    for element in soup.find_all(
        class_=lambda value: value and any(
            word in str(value).lower()
            for word in ["donat", "cookie", "banner", "advert"]
        )
    ):
        element.decompose()


    for link in soup.find_all(
        "a",
        href=lambda href: href and "/fundraising/" in href
    ):
        parent_li = link.find_parent("li")
        if parent_li:
            parent_li.decompose()
        else:
            link.decompose()
    

    title = soup.title.get_text(strip=True) if soup.title else ""

    text = soup.get_text(separator=" ", strip=True)
    text = " ".join(text.split())

    access_indicators = detect_static_restrictions(soup, text)

    text = text.replace("Last updated", "")

    links = []
    documents = []

    document_extensions = (
        ".pdf", ".doc", ".docx", ".xls", ".xlsx",
        ".ppt", ".pptx", ".odt", ".ods", ".txt"
    )

    for tag in soup.find_all("a", href=True):
        link = urljoin(url, tag["href"])

        if urlparse(link).scheme in ("http", "https"):
            links.append(link)

            if urlparse(link).path.lower().endswith(document_extensions):
                documents.append(link)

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
        "structured_types": structured_types,
        "access_indicators": access_indicators,
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat()
    }


def save_scraped_website(url, topic):
    result = scrape_website(url)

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

    access_indicators = result.get("access_indicators", [])

    if access_indicators:
        return {
            "status": "ACCESS_RESTRICTED",
            "message": "Authentication or access-restriction page detected.",
            "matched_indicators": access_indicators,
            "records_saved": 0
        }

    if not text or len(text) < 100:
        return {
            "status": "NO_CONTENT",
            "message": "Insufficient readable content extracted.",
            "records_saved": 0
        }

    # Detect login and access-restriction pages
    restricted_phrases = [
        "sign in to continue",
        "log in to continue",
        "login to continue",
        "create an account to continue",
        "access denied",
        "request blocked",
        "verify you are human",
        "unusual traffic",
        "security challenge",
        "captcha",
        "enable javascript and cookies to continue"
    ]

    page_content = (title + " " + text[:5000]).lower()

    matched_phrases = [
        phrase for phrase in restricted_phrases
        if phrase in page_content
    ]

    if matched_phrases:
        return {
            "status": "ACCESS_RESTRICTED",
            "message": "Login, CAPTCHA or access-restriction page detected.",
            "matched_indicators": matched_phrases,
            "records_saved": 0
        }

    document_results = bulk_extract_documents(
        result.get("documents", []),
        topic,
        max_documents=10
    )

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        print("Website content unchanged. Skipping storage.")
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