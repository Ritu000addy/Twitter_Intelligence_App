from backend.collectors.feed_scraper import scrape_feed

feed_url = "https://feeds.bbci.co.uk/news/rss.xml"
topic = "BBC News Monitoring"

entries = scrape_feed(feed_url, topic)

print("Total entries collected:", len(entries))

for entry in entries[:10]:
    print("\nTitle:", entry["title"])
    print("URL:", entry["url"])
    print("New record inserted:", entry["inserted"])