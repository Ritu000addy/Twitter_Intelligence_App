import requests
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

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