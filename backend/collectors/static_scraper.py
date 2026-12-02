
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone
import hashlib

from backend.database import save_post
from backend.collectors.change_detector import detect_content_change
from backend.collectors.http_utils import fetch_with_retry

HEADERS = {
    "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
}


def scrape_website(url):
    response = fetch_with_retry(
        url,
        headers=HEADERS,
        timeout=20
    )

    soup = BeautifulSoup(response.text, "html.parser")

    # Remove unnecessary elements
    for element in soup([
    "script", "style", "nav", "footer", "header",
    "aside", "form"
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

    text = text.replace("Last updated", "")

    links = []

    for tag in soup.find_all("a", href=True):
        link = urljoin(url, tag["href"])

        if urlparse(link).scheme in ("http", "https"):
            links.append(link)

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


def save_scraped_website(url, topic):
    result = scrape_website(url)

    text = result.get("text", "").strip()

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No readable content extracted.",
            "records_saved": 0
        }

    change = detect_content_change(url, text)

    if change["status"] == "UNCHANGED":
        print("Website content unchanged. Skipping storage.")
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