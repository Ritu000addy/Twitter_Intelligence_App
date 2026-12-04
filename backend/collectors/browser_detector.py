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
        "network_responses": [],
        "api_endpoints": [],
        "network_signals": [],
        "pagination_signals": [],
        "scroll_signals": [],
        "access_signals": [],
        "embedded_content": False,
        "embedded_types": [],
        "embedded_urls": [],
        "embedded_signals": []
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            try:
                page = browser.new_page()

                def capture_response(response):
                    try:
                        content_type = response.headers.get(
                            "content-type", ""
                        ).lower()

                        request = response.request
                        resource_type = request.resource_type
                        response_url = response.url

                        is_api = (
                            resource_type in ("xhr", "fetch")
                            or "/api" in response_url.lower()
                            or "graphql" in response_url.lower()
                            or any(
                                item in content_type
                                for item in ("json", "xml")
                            )
                        )

                        if not is_api:
                            return

                        if len(result["network_responses"]) >= 50:
                            return

                        network_data = {
                            "url": response_url,
                            "status": response.status,
                            "method": request.method,
                            "resource_type": resource_type,
                            "content_type": content_type
                        }

                        result["network_responses"].append(network_data)

                        if (
                            "/api/" in response_url.lower()
                            or "graphql" in response_url.lower()
                        ):
                            if response_url not in result["api_endpoints"]:
                                result["api_endpoints"].append(response_url)

                        if "json" in content_type:
                            result["api_responses"].append({
                                "url": response_url,
                                "status": response.status
                            })

                        result["network_signals"].append(
                            f"{resource_type.upper()} response: {response.status}"     
                        )

                    except Exception:
                        pass

                page.on("response", capture_response)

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

                # Embedded-content detection
                embedded_selectors = {
                    "iframe": "iframe",
                    "video": "video",
                    "audio": "audio",
                    "object": "object",
                    "embed": "embed"
                }

                for content_type, selector in embedded_selectors.items():
                    elements = page.locator(selector).all()

                    if elements:
                        result["embedded_content"] = True
                        result["embedded_types"].append(content_type)
                        result["embedded_signals"].append(
                            f"{len(elements)} {content_type} element(s) detected"
                        )

                    for element in elements:
                        source = (
                            element.get_attribute("src")
                            or element.get_attribute("data")
                        )

                        if source:
                            absolute_url = page.evaluate(
                                "(url) => new URL(url, document.baseURI).href",
                                source
                            )

                            if absolute_url not in result["embedded_urls"]:
                                result["embedded_urls"].append(absolute_url)

                # Generic embedded widgets and containers
                generic_embed_selector = (
                    '[data-embed], '
                    '[data-embedded], '
                    '[data-widget], '
                    '[data-iframe]'
                )

                generic_embeds = page.locator(
                    generic_embed_selector
                ).all()

                if generic_embeds:
                    result["embedded_content"] = True
                    result["embedded_types"].append(
                        "embedded_container"
                    )

                    result["embedded_signals"].append(
                        f"{len(generic_embeds)} generic embedded container(s) detected"
                    )

                for element in generic_embeds:
                    source = (
                        element.get_attribute("src")
                        or element.get_attribute("data")
                        or element.get_attribute("data-url")
                        or element.get_attribute("data-src")
                    )

                    if source:
                        absolute_url = page.evaluate(
                            "(url) => new URL(url, document.baseURI).href",
                            source
                        )

                        if absolute_url not in result["embedded_urls"]:
                            result["embedded_urls"].append(absolute_url)

                # Generic Shadow DOM detection
                shadow_data = page.evaluate("""
                    () => {
                        const roots = []; 
                        const urls = [];

                        function inspect(root) {
                            for (const element of root.querySelectorAll("*")) {
                                if (element.shadowRoot) {
                                    roots.push(element.tagName.toLowerCase());
                                    inspect(element.shadowRoot);
                                }

                                const source =
                                    element.getAttribute("src") ||
                                    element.getAttribute("data-src") ||
                                    element.getAttribute("data-url");

                                if (source) {
                                    try {
                                        urls.push(
                                            new URL(source, document.baseURI).href
                                        );
                                    } catch (e) {}
                                }
                            }
                        }

                        inspect(document);

                        return {
                            root_count: roots.length,
                            urls: [...new Set(urls)]
                        };
                    }
                """)

                if shadow_data["root_count"] > 0:
                    result["embedded_content"] = True
                    result["embedded_types"].append("shadow_dom")
                    result["embedded_signals"].append(
                        f'{shadow_data["root_count"]} open Shadow DOM root(s) detected'
                    )

                for source in shadow_data["urls"]:
                    if source not in result["embedded_urls"]:
                        result["embedded_urls"].append(source)

                # Detect embedded frames
                for frame in page.frames:
                    if frame == page.main_frame:
                        continue

                    result["embedded_content"] = True

                    if "iframe" not in result["embedded_types"]:
                        result["embedded_types"].append("iframe")

                    if frame.url and frame.url not in result["embedded_urls"]:
                        result["embedded_urls"].append(frame.url)

            finally:
                browser.close()
        
    except Exception as e:
        result["error"] = str(e)
       
    return result