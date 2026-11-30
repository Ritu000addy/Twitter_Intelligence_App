from backend.collectors.dynamic_scraper import save_dynamic_website
from backend.database import get_posts, initialize_database

initialize_database()

url = "https://quotes.toscrape.com/js/"
topic = "Dynamic Website Monitoring"

inserted = save_dynamic_website(url, topic)

print("New records inserted:", inserted)

posts = get_posts(topic)

print("Total records for topic:", len(posts))

for post in posts:
    print("\nStored URL:", post["url"])
    print("Stored text length:", len(post["text"]))