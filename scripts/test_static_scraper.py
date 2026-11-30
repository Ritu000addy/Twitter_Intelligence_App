from backend.collectors.static_scraper import save_scraped_website
from backend.database import get_posts, initialize_database

initialize_database()

url = "https://www.djangoproject.com/"
topic = "Python Website Monitoring"

inserted = save_scraped_website(url, topic)

print("New records inserted:", inserted)

posts = get_posts(topic)

print("Total records for topic:", len(posts))

for post in posts:
    print("\nStored URL:", post["url"])
    print("Stored text length:", len(post["text"]))