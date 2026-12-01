import requests
import time


def fetch_with_retry(url, headers=None, max_retries=3, timeout=20):

    for attempt in range(max_retries):
        try:
            response = requests.get(
                url,
                headers=headers or {},
                timeout=timeout
            )

            if response.status_code == 429 or response.status_code >= 500:

                if attempt < max_retries - 1:
                    retry_after = response.headers.get("Retry-After")

                    try:
                        wait_seconds = (
                            min(float(retry_after), 120)
                            if retry_after else 2 ** (attempt + 1)
                        )
                    except ValueError:
                        wait_seconds = 2 ** (attempt + 1)

                    print(
                        f"HTTP {response.status_code}. "
                        f"Retrying in {wait_seconds} seconds..."
                    )

                    time.sleep(wait_seconds)
                    continue

            response.raise_for_status()
            return response

        except (requests.Timeout, requests.ConnectionError) as error:

            if attempt == max_retries - 1:
                raise

            wait_seconds = 2 ** (attempt + 1)

            print(
                f"Request failed: {error}. "
                f"Retrying in {wait_seconds} seconds..."
            )

            time.sleep(wait_seconds)

    raise requests.RequestException(
        f"Failed after {max_retries} attempts: {url}"
    )