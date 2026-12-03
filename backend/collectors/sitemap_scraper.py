import time
import xml.etree.ElementTree as ET

from backend.collectors.http_utils import fetch_with_retry
from backend.collectors.static_scraper import save_scraped_website


def extract_sitemap_urls(sitemap_url):
    response = fetch_with_retry(sitemap_url)

    root = ET.fromstring(response.content)

    namespace = {
        "sm": "http://www.sitemaps.org/schemas/sitemap/0.9"
    }

    urls = []

    if root.tag.endswith("sitemapindex"):
        for sitemap in root.findall(".//sm:sitemap/sm:loc", namespace):
            if sitemap.text:
                child_url = sitemap.text.strip()
                urls.extend(extract_sitemap_urls(child_url))

    else:
        for element in root.findall(".//sm:loc", namespace):
            if element.text:
                urls.append(element.text.strip())

    return list(dict.fromkeys(urls))


def save_sitemap_pages(sitemap_url, topic, max_pages=20, delay_seconds=2):
    urls = extract_sitemap_urls(sitemap_url)

    if not urls:
        return {
            "status": "NO_CONTENT",
            "message": "No URLs discovered in the sitemap.",
            "records_saved": 0
        }

    saved_count = 0
    processed_count = 0
    unchanged_count = 0
    failed_count = 0
    no_content_count = 0
    restricted_count = 0
    documents_discovered = 0
    documents_processed = 0
    documents_saved = 0

    for index, url in enumerate(urls[:max_pages]):
        if index > 0:
            time.sleep(delay_seconds)

        try:
            result = save_scraped_website(url, topic)

            if not isinstance(result, dict):
                failed_count += 1
                continue

            page_status = result.get("status")

            document_summary = result.get("documents", {})

            documents_discovered += document_summary.get("documents_discovered", 0)
            documents_processed += document_summary.get("documents_processed", 0)

            for document in document_summary.get("results", []):
                documents_saved += document.get("records_saved", 0)

            if page_status == "SUCCESS":
                saved_count += result.get("records_saved", 0)
                processed_count += 1

            elif page_status == "UNCHANGED":
                unchanged_count += 1
                processed_count += 1

            elif page_status == "NO_CONTENT":
                no_content_count += 1

            elif page_status == "ACCESS_RESTRICTED":
                restricted_count += 1

            else:
                failed_count += 1

        except Exception as error:
            failed_count += 1
            print(f"Failed to collect {url}: {error}")

    if saved_count > 0:
        status = "SUCCESS"
    elif processed_count > 0:
        status = "UNCHANGED"
    elif failed_count > 0:
        status = "ERROR"
    else:
        status = "NO_CONTENT"

    return {
        "status": status,
        "discovered_urls": len(urls),
        "processed_pages": processed_count,
        "records_saved": saved_count,
        "unchanged_pages": unchanged_count,
        "no_content_pages": no_content_count,
        "restricted_pages": restricted_count,
        "failed_pages": failed_count,
        "documents_discovered": documents_discovered,
        "documents_processed": documents_processed,
        "document_records_saved": documents_saved
    }