import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

from backend.collectors.http_utils import fetch_with_retry
from backend.collectors.browser_detector import inspect_browser_behavior

HEADERS = {
    "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
}


def detect_source_method(url):
    try:
        response = fetch_with_retry(
            url,
            headers=HEADERS,
            timeout=20,
        )

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        content = response.content

        # PDF detection
        if "application/pdf" in content_type or content.startswith(b"%PDF"):
            return {
                "method": "pdf",
                "confidence": "high",
                "reason": "PDF document detected."
            }

        # XML and feed detection
        if "xml" in content_type:
            root = ET.fromstring(content)
            root_tag = root.tag.split("}")[-1].lower()

            if root_tag in ["urlset", "sitemapindex"]:
                return {
                    "method": "sitemap",
                    "confidence": "high",
                    "reason": "XML sitemap detected."
                }

            if root_tag in ["rss", "feed"]:
                return {
                    "method": "feed",
                    "confidence": "high",
                    "reason": "RSS or Atom feed detected."
                }

        # HTML inspection
        soup = BeautifulSoup(content, "html.parser")

        for link in soup.find_all("link", href=True):
            rel = link.get("rel", [])
            rel_text = " ".join(rel).lower()
            href = urljoin(url, link["href"]).lower()

            if "alternate" in rel_text and (
                "rss" in link.get("type", "").lower()
                or "atom" in link.get("type", "").lower()
            ):
                return {
                    "method": "feed",
                    "confidence": "high",
                    "reason": "RSS/Atom feed discovered in page metadata.",
                    "feed_url": href
                }

        # Browser-based pagination and infinite-scroll detection
        browser_result = inspect_browser_behavior(url)

        if browser_result["has_infinite_scroll"]:
            return {
                "method": "infinite_scroll",
                "confidence": "high",
                "reason": "JavaScript-based infinite scrolling detected.",
                "signals": browser_result["scroll_signals"]
            }

        if browser_result["has_pagination"]:
            return {
                "method": "pagination",
                "confidence": "high",
                "reason": "Next-page navigation detected.",
                "signals": browser_result["pagination_signals"]
            }

        # JavaScript-dependent website indicators
        html = content.decode(
            response.encoding or "utf-8",
            errors="ignore"
        ).lower()

        dynamic_indicators = [
            "__next_data__",
            "__nuxt__",
            "data-reactroot",
            "id=\"root\"",
            "id=\"app\"",
            "enable javascript",
            "javascript",
            "window.onload",
            "document.createelement"
        ]

        body_text = soup.body.get_text(strip=True) if soup.body else ""

        has_scripts = len(soup.find_all("script")) > 0
        has_little_content = len(body_text) < 200

        if has_scripts and has_little_content:
            return {
                "method": "dynamic",
                "confidence": "high",
                "reason": "Page contains scripts but very little initial HTML content."
            }

        if any(item in html for item in dynamic_indicators):
            return {
                "method": "dynamic",
                "confidence": "medium",
                "reason": "JavaScript-dependent rendering indicators detected."
            }

        browser_result = inspect_browser_behavior(url)

        if browser_result["has_dynamic_content"]:
            return {
                "method": "dynamic",
                "confidence": "medium",
                "reason": "Dynamic content detected through browser inspection."
            }

        return {
            "method": "static",
            "confidence": "medium",
            "reason": "Readable HTML content detected."
        }

    except Exception as e:
        return {
            "method": None,
            "confidence": "low",
            "reason": str(e)
        }