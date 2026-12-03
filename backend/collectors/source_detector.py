from attr import attrs
from torch.ao.quantization.fx.utils import return_arg_list

import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse



from bs4 import BeautifulSoup

from backend.collectors.http_utils import fetch_with_retry
from backend.collectors.browser_detector import inspect_browser_behavior

HEADERS = {
    "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
}


def detect_source_method(url):
    result = {
        "method": None,
        "confidence": "low",
        "reason": "",
        "signals": [],
        "requires_login": False,
        "has_captcha": False,
        "access_restricted": False,
        "http_status": None,
        "feed_url": None,
        "content_type": None,
        "structured_data": False,
        "embedded_content": False,
        "embedded_types": [],
        "embedded_urls": []
    }

    try:
        response = fetch_with_retry(
            url,
            headers=HEADERS,
            timeout=20,
        )

        result["http_status"] = response.status_code
        result["content_type"] = response.headers.get(
            "Content-Type", ""
        ).lower()

        content = response.content
        content_type = result["content_type"]

        if response.status_code in (401,403,407):
            result["access_restricted"] = True
            result["requires_login"] = response.status_code == 401
            result["method"] = "dynamic"
            result["reason"] = (
                f"Access restricted by server (HTTP {response.status_code})."
            )
            return result

        # PDF detection
        if "application/pdf" in content_type or content.startswith(b"%PDF"):
            result.update({
                "method": "pdf",
                "confidence": "high",
                "reason": "PDF document detected."
            })
            return result

        # XML, sitemap and feed detection
        if "xml" in content_type or content.lstrip().startswith(b"<?xml"):
            try:
                root = ET.fromstring(content)
                root_tag = root.tag.split("}")[-1].lower()

                if root_tag in ["urlset", "sitemapindex"]:
                    result.update({
                        "method": "sitemap",
                        "confidence": "high",
                        "reason": "XML sitemap detected."
                    })
                    return result

                if root_tag in ("rss", "feed"):
                    result.update({
                        "method": "feed",
                        "confidence": "high",
                        "reason": "RSS or Atom feed detected."
                    })
                    return result

            except ET.ParseError:
                result["signals"].append("Invalid XML response")

    
        # JSON respnse
        if "application/json" in content_type:
            result.update({
                "method": "dynamic",
                "confidence": "high",
                "reason": "JSON response detected; browser or structured-data inspection may be needed."
            })
            return result

        # HTML inspection
        soup = BeautifulSoup(content, "html.parser")

        # Detect embedded content
        embedded_types = []
        embedded_urls = []

        for tag_name in ("iframe", "embed", "object", "video", "audio"):
            for tag in soup.find_all(tag_name):
                embedded_types.append(tag_name)

                embedded_url = (
                    tag.get("src")
                    or tag.get("data")
                    or tag.get("data-src")
                )

                if tag_name == "video":
                    for source_tag in tag.find_all("source"):
                        source_url = source_tag.get("src") or source_tag.get("data-src")
                        if source_url:
                            embedded_urls.append(urljoin(url, source_url))

                if embedded_url:
                    absolute_url = urljoin(url, embedded_url)
                    parsed_url = urlparse(absolute_url)

                    auth_indicators = [
                        "login", "signin", "sign-in",
                        "auth", "oauth", "account",
                        "googletagmanager", "google-analytics",
                        "doubleclick", "hotjar", "segment"
                    ]

                    is_auth_url = (
                        any(term in parsed_url.netloc.lower()
                            for term in auth_indicators)
                        or any(term in parsed_url.path.lower()
                                for term in auth_indicators)
                    )

                    if not is_auth_url:
                        embedded_urls.append(absolute_url)

        result["embedded_content"] = bool(embedded_types)
        result["embedded_types"] = sorted(set(embedded_types))
        result["embedded_urls"] = list(set(embedded_urls))

        if embedded_types:
            result["signals"].append(
                "Embedded content detected: "
                + ", ".join(result["embedded_types"])
            )

        # Discover RSS / Atom feeds
        for link in soup.find_all("link", href=True):
            rel = link.get("rel", [])
            rel_text = " ".join(rel).lower()
            link_type = link.get("type", "").lower()

            if "alternate" in rel_text and (
                "rss" in link_type or "atom" in link_type
            ):
                result["feed_url"] = urljoin(url, link["href"])
                result["signals"].append("RSS/Atom feed metadata found")
                break
                
        # Detect structured data
        structured_scripts = soup.find_all(
            "script",
            type = "application/ld+json"
        )

        result["structured_data"] = bool(structured_scripts)

        # Detect embedded JSON
        json_scripts = soup.find_all(
            "script",
            attrs={"type": "application/json"}
        )

        framework_json = soup.find_all(
            "script",
            id=["__NEXT_DATA__", "__NUXT_DATA__"]
        )

        if json_scripts or framework_json:
            result["embedded_content"] = True
            result["embedded_types"].append("embedded_json")
            result["signals"].append("Embedded JSON data found")

        if structured_scripts:
            result["signals"].append("JSON-LD structured data found")

        # Detect login and CAPTCHA indicators in initial HTML
        html = content.decode(
            response.encoding or "utf-8",
            errors = "ignore"
        ).lower()

        login_indicators = [
            'type="password"',
            "type='password'",
            "sign in to continue",
            "log in to continue",
            "login required",
            "authentication required"
        ]

        captcha_indicators = [
            "captcha",
            "g-recaptcha",
            "h-captcha",
            "cf-challenge",
            "verify you are human"
        ]

        if any(item in html for item in login_indicators):
            result["requires_login"] = True
            result["signals"].append("Login indicators found in HTML")

        if any(item in html for item in captcha_indicators):
            result["has_captcha"] = True
            result["access_restricted"] = True
            result["signals"].append("CAPTCHA or security challenge detected")

       
        # Browser inspection
        browser_result = inspect_browser_behavior(url)

        for key in (
            "requires_login",
            "has_captcha",
            "access_restricted"
        ):
            result[key] = result[key] or browser_result.get(key, False)

        result["signals"].extend(
            browser_result.get("access_signals", [])
        )

        if result["requires_login"] or result["has_captcha"]:
            result["access_restricted"] = True

        if result["access_restricted"]:
            result.update({
                "method": "dynamic",
                "confidence": "high",
                "reason": "Login or access restriction indicators detected."
            })
            return result

        # Detect API-backed content
        api_responses = browser_result.get("api_responses", [])

        if api_responses:
            result["signals"].append(
                f"{len(api_responses)} API response(s) detected"
            )

        # Collection-method detection
        if browser_result.get("has_infinite_scroll"):
            result.update({
                "method": "infinite_scroll",
                "confidence": "high",
                "reason": "JavaScript-based infinite scrolling detected."
            })
            result["signals"].extend(
                browser_result.get("scroll_signals", [])
            )
            return result

        if browser_result.get("has_pagination"):
            result.update({
                "method": "pagination",
                "confidence": "high",
                "reason": "Next-page navigation detected."
            })
            result["signals"].extend(
                browser_result.get("pagination_signals", [])
            )
            return result
        
        if browser_result.get("api_responses"):
            result.update({
                "method": "dynamic",
                "confidence": "high",
                "reason": "API-backed content detected through browser network monitoring."
            })
            return result
        

        if browser_result.get("has_dynamic_content"):
            result.update({
                "method": "dynamic",
                "confidence": "high",
                "reason": "Dynamic content detected through browser inspection."
            })
            return result

        # Static HTML analysis
        body_text = soup.body.get_text(" ", strip=True) if soup.body else ""
        has_scripts = bool(soup.find_all("script"))
        

        dynamic_indicators = [
            "__next_data__",
            "__nuxt__",
            "data-reactroot",
            'id="root"',
            'id="app"',
            "window.__initial_state__",
            "enable javascript",
        ]

        if has_scripts and len(body_text) < 200:
            result.update({
                "method": "dynamic",
                "confidence": "medium",
                "reason": "Scripts found with very little readable initial HTML."
            })
            return result

        if any(item in html for item in dynamic_indicators):
            result.update({
                "method": "dynamic",
                "confidence": "medium",
                "reason": "JavaScript application indicators detected."
            })
            return result

        if result["feed_url"]:
            result.update({
                "method": "feed",
                "confidence": "high",
                "reason": "RSS/Atom feed discovered in page metadata."
            })
            return result

        result.update({
            "method": "static",
            "confidence": "high" if len(body_text) >= 200 else "medium",
            "reason": "Readable HTML content detected."
        })

        return result

    except Exception as e:
        result["reason"] = str(e)
        result["signals"].append("Source detection failed")
        return result