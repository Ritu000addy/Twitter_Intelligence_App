from backend.collectors.pagination_scraper import scrape_infinite_scroll

url = "https://quotes.toscrape.com/scroll"

result = scrape_infinite_scroll(url, max_scrolls=5)

print("\nWebsite:", result["source_url"])
print("Title:", result["title"])
print("Content length:", len(result["text"]))
print("Links found:", len(result["links"]))
print("Content hash:", result["content_hash"])

print("\nExtracted content:")
print(result["text"][:2000])