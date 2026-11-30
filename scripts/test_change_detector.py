from backend.collectors.change_detector import detect_content_change
from backend.database import initialize_database, save_post

initialize_database()

url = "https://example.com/change-test-002"
topic = "Change Detection Test"

original_text = "This is the original website content."

print("First check:")
print(detect_content_change(url, original_text))

save_post({
    "post_id": "change_test_002",
    "topic": topic,
    "text": original_text,
    "url": url
})

print("\nSecond check:")
print(detect_content_change(url, original_text))

print("\nThird check:")
print(
    detect_content_change(
        url,
        "This is updated website content."
    )
)