from backend.collectors.file_extractor import save_pdf_document
from backend.database import initialize_database, get_posts

initialize_database()

pdf_url = "https://filedone.ai/sample-files/sample-scanned-page.pdf"
topic = "PDF Document Monitoring"

inserted = save_pdf_document(pdf_url, topic)

print("\nNew records inserted:", inserted)

posts = get_posts(topic)

print("Total records:", len(posts))

for post in posts:
    print("\nStored URL:", post["url"])
    print("Stored text:", post["text"])