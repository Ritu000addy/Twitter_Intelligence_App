from backend.collectors.static_scraper import save_scraped_website
from backend.collectors.dynamic_scraper import save_dynamic_website
from backend.collectors.feed_scraper import scrape_feed
from backend.collectors.sitemap_scraper import save_sitemap_pages
from backend.collectors.file_extractor import save_pdf_document
from backend.collectors.dom_monitor import save_dom_monitor
from backend.collectors.pagination_scraper import save_infinite_scroll_website, save_paginated_website
from backend.collectors.source_detector import detect_source_method


def collect_with_method(method, url, topic, source):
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
            raise ValueError("A CSS selector is required for DOM monitoring.")
        return save_dom_monitor(url, selector, topic)

    raise ValueError(f"Unsupported collection method: {method}")


def run_source(source):
    url = source["source_url"]
    topic = source.get("topic") or source["source_name"]

    detection = detect_source_method(url)

    if detection.get("access_restricted"):
        return {
            "status": "ACCESS_RESTRICTED",
            "message": detection.get("reason"),
            "requires_login": detection.get("requires_login"),
            "has_captcha": detection.get("has_captcha"),
            "records_saved": 0
        }

    detected_method = detection.get("method")
    stored_method = source.get("collection_method")

    # Preserve explicitly configured DOM monitoring.
    if stored_method == "dom":
        primary_method = "dom"
    else:
        primary_method = detected_method or stored_method

    
    fallback_methods = {
        "static": ["dynamic"],
        "dynamic": ["static"],
        "pagination": ["dynamic", "static"],
        "infinite_scroll": ["dynamic", "static"],
        "feed": ["static", "dynamic"],
        "sitemap": ["static", "dynamic"],
        "pdf": [],
        "dom": ["dynamic", "static"],
    }

    methods_to_try = [primary_method]

    for method in fallback_methods.get(primary_method, []):
        if method not in methods_to_try:
            methods_to_try.append(method)

    attempts = []

    for method in methods_to_try:
        try:
            result = collect_with_method(method, url, topic, source)

            if not isinstance(result, dict):
                attempts.append({
                    "method": method,
                    "status": "INVALID_RESULT",
                })
                continue

            status = str(result.get("status") or "ERROR").upper()

            if status in ("SUCCESS", "UNCHANGED"):
                result["collector_used"] = method
                result["fallback_used"] = method != primary_method
                result["attempts"] = attempts
                return result

            attempts.append({
                "method": method,
                "status": status,
                "message": result.get("message") or result.get("error"),
            })

            if status == "ACCESS_RESTRICTED":
                return result

        except Exception as exc:
            attempts.append({
                "method": method,
                "status": "ERROR",
                "message": str(exc),
            })

    return {
        "status": "NO_CONTENT",
        "message": "All suitable collection methods failed.",
        "records_saved": 0,
        "attempts": attempts,
    }