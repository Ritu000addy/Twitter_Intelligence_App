from backend.collectors.pagination_scraper import scrape_paginated_website

url = "https://quotes.toscrape.com/"

result = scrape_paginated_website(url, max_pages=5)

print("\nWebsite:", result["source_url"])
print("Title:", result["title"])
print("Pages visited:", len(result["visited_pages"]))
print("Page URLs:", result["visited_pages"])
print("Content length:", len(result["text"]))
print("Links found:", len(result["links"]))

print("\nExtracted content:")
print(result["text"][:2000])