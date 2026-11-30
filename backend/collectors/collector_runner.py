from backend.collectors.static_scraper import save_scraped_website
from backend.collectors.dynamic_scraper import save_dynamic_website
from backend.collectors.feed_scraper import scrape_feed
from backend.collectors.sitemap_scraper import save_sitemap_pages
from backend.collectors.file_extractor import save_pdf_document
from backend.collectors.dom_monitor import save_dom_monitor
from backend.collectors.pagination_scraper import save_infinite_scroll_website
from backend.collectors.pagination_scraper import save_paginated_website

def run_source(source):
    url = source["source_url"]
    topic = source.get("topic") or source["source_name"]
    method = source["collection_method"]

    if method == "static":
        return save_scraped_website(url, topic)

    elif method == "dynamic":
        return save_dynamic_website(url, topic)

    elif method == "feed":
        return scrape_feed(url, topic)

    elif method == "sitemap":
        return save_sitemap_pages(url, topic)

    elif method == "pdf":
        return save_pdf_document(url, topic)

    elif method == "infinite_scroll":
        return save_infinite_scroll_website(url, topic)

    elif method == "pagination":
        return save_paginated_website(url, topic)

    elif method == "dom":
        selector = source.get("selector")

        if not selector:
            raise ValueError(
                "A CSS selector is required for DOM monitoring."
            )

        return save_dom_monitor(url, selector, topic)

    else:
        raise ValueError(
            f"Unsupported collection method: {method}"
        )