import requests
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from backend.collectors.static_scraper import save_scraped_website

def extract_sitemap_urls(sitemap_url):
    headers = {
        "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
    }

    response = requests.get(
        sitemap_url,
        headers=headers,
        timeout=20
    )

    response.raise_for_status()

    root = ET.fromstring(response.content)

    namespace = {
        "sm": "http://www.sitemaps.org/schemas/sitemap/0.9"
    }

    urls = []

    # Handle sitemap index files
    if root.tag.endswith("sitemapindex"):
        for sitemap in root.findall(".//sm:sitemap/sm:loc", namespace):
            if sitemap.text:
                child_url = sitemap.text.strip()
                urls.extend(extract_sitemap_urls(child_url))

    # Handle regular URL sitemaps
    else:
        for element in root.findall(".//sm:loc", namespace):
            if element.text:
                urls.append(element.text.strip())

    return list(dict.fromkeys(urls))


def save_sitemap_pages(sitemap_url, topic, max_pages=20, delay_seconds=2):
    urls = extract_sitemap_urls(sitemap_url)

    saved_count = 0
    processed_count = 0

    for index, url in enumerate(urls[:max_pages]):
        if index>0:
            time.sleep(delay_seconds)
        try:
            saved_count += save_scraped_website(url, topic)
            processed_count += 1
        except Exception as error:
            print(f"Failed to collect {url}: {error}")

    return {
        "discovered_urls": len(urls),
        "processed_pages": processed_count,
        "new_records_saved": saved_count
    }