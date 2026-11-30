from backend.collectors.dom_monitor import save_dom_monitor
from backend.database import initialize_database, get_posts

initialize_database()

url = "https://quotes.toscrape.com/"
selector = ".quote .text"
topic = "DOM Monitoring Test"

inserted = save_dom_monitor(url, selector, topic)

print("\nNew records inserted:", inserted)

posts = get_posts(topic)

print("Total records:", len(posts))