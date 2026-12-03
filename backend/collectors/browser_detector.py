from playwright.sync_api import sync_playwright


def inspect_browser_behavior(url):
    result = {
        "has_pagination": False,
        "has_infinite_scroll": False,
        "has_dynamic_content": False,
        "requires_login": False,
        "has_captcha": False,
        "access_restricted": False,
        "http_status": None,
        "api_responses": [],
        "pagination_signals": [],
        "scroll_signals": [],
        "access_signals": []
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            try:
                page = browser.new_page()

                page.on(
                    "response",
                    lambda response: result["api_responses"].append({
                        "url": response.url,
                        "status": response.status
                    })
                    if (
                        "json" in response.headers.get("content-type", "").lower()
                        and len(result["api_responses"]) <20
                    )
                    else None
                )

                response = page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=30000
                )

                if response:
                    result["http_status"] = response.status

                page.wait_for_timeout(2000)

                html = page.content().lower()

                body_text = page.locator("body").inner_text(
                    timeout=10000
                ).lower()

                # Access restriction detection
                if result["http_status"] in [401,403,429]:
                    result["access_restricted"] = True 
                    result["access_signals"].append(
                        f"HTTP {result['http_status']} response"
                    )

                # Login detection
                if page.locator('input[type="password"]').count() >0:
                    result["requires_login"] = True
                    result["access_signals"].append(
                        "Password input detected"
                    )

                login_terms = [
                    "sign in to continue",
                    "log in to continue",
                    "login required",
                    "please log in",
                    "please sign in"
                ]

                if any(term in body_text for term in login_terms):
                    result["requires_login"] = True
                    result["access_signals"].append(
                        "Login requirement text detected"
                    )

                # CAPTCHA detection
                captcha_terms = [
                    "captcha",
                    "verify you are human",
                    "are you a robot",
                    "securiity challenge"
                ]

                if any(term in html for term in captcha_terms):
                    result["has_captcha"] = True
                    result["access_restricted"] = True
                    result["access_signals"].append(
                        "CAPTCHA or security challenge detected"
                    )

                # Pagination detection
                pagination_selectors = [
                    "a[rel='next']",
                    "a.next",
                    "li.next a",
                    "button[aria-label*='next' i]"
                ]

                for selector in pagination_selectors:
                    if page.locator(selector).count() > 0:
                        result["has_pagination"] = True
                        result["pagination_signals"].append(
                            f"Pagination selector: {selector}"
                        )

                # Load more detection
                load_more_terms = [
                    "load more",
                    "show more",
                    "next page"
                ]

                for term in load_more_terms:
                    if page.get_by_text(
                        term,
                        exact=False
                    ).count() > 0:
                        result["has_pagination"] = True
                        result["pagination_signals"].append(
                            f"Load-more control: {term}"
                        )

                # Infinite-scroll detection
                scripts = " ".join(
                    page.locator("script").all_text_contents()
                ).lower()

                scroll_indicators = [
                    "onscroll",
                    "scrollheight",
                    "intersectionobserver",
                    "infinite-scroll",
                    "infinite_scroll"
                ]

                for indicator in scroll_indicators:
                    if indicator in scripts:
                        result["has_infinite_scroll"] = True
                        result["scroll_signals"].append(indicator)

                # Dynammic content detection
                dynamic_indicators = [
                    "fetch(",
                    "xmlhttprequest",
                    "axios",
                    "appendchild",
                    "innerhtml",
                    "createelement"
                ]

                if any(item in scripts for item in dynamic_indicators):
                    result["has_dynamic_content"] = True

                if len(scripts) > 0 and len(body_text.strip()) < 200:
                    result["has_dynamic_content"] = True

            finally:
                browser.close()
        
    except Exception as e:
        result["error"] = str(e)
       
    return result