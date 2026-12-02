
from playwright.sync_api import sync_playwright


def inspect_browser_behavior(url):
    result = {
        "has_pagination": False,
        "has_infinite_scroll": False,
        "has_dynamic_content": False,
        "pagination_signals": [],
        "scroll_signals": []
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        page = browser.new_page()

        page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=30000
        )

        page.wait_for_timeout(2000)

        # Inspect pagination links
        pagination_links = page.locator(
            "a[rel='next'], a.next, li.next a"
        )

        if pagination_links.count() > 0:
            result["has_pagination"] = True
            result["pagination_signals"].append(
                "Next-page link detected"
            )

        # Inspect visible pagination text
        next_text = page.get_by_text(
            "Next",
            exact=False
        )

        if next_text.count() > 0:
            result["has_pagination"] = True
            result["pagination_signals"].append(
                "Next-page text detected"
            )

        # Inspect JavaScript scrolling behavior
        script_text = page.locator("script").all_text_contents()

        combined_scripts = " ".join(script_text).lower()

        # Detect data embedded in JavaScript
        if any(
            marker in combined_scripts
            for marker in [
                "var data =",
                "let data =",
                "const data =",
                "window.__initial_state__",
                "window.__data__"
            ]
        ):
            result["has_dynamic_content"] = True

        scroll_indicators = [
            "onscroll",
            "scrolltop",
            "scrollheight",
            "intersectionobserver",
            "infinite-scroll",
            "infinite_scroll"
        ]

        for indicator in scroll_indicators:
            if indicator in combined_scripts:
                result["has_infinite_scroll"] = True
                result["scroll_signals"].append(indicator)

        # Inspect dynamically loaded content
        body_text = page.locator("body").inner_text()

        if len(script_text) >0 and (
            len(body_text.strip()) <200
            or any(
                indicator in combined_scripts
                for indicator in [
                    "fetch(",
                    "xmlhttprequest",
                    "axios",
                    "document.createelement",
                    "innerhtml",
                    "appendchild",
                    "intersectionobserver"
                ]
            )
        ):
            result["has_dynamic_content"] = True

        browser.close()

    return result
