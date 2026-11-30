from backend.collectors.scheduler import (
    schedule_website_check,
    scheduler
)

url = "https://quotes.toscrape.com/"
topic = "Scheduled Website Monitoring"

schedule_website_check(
    url,
    topic,
    interval_minutes=15
)

job = scheduler.get_job(f"website_{url}")

if job:
    print("\nScheduler test successful.")
    print("Job ID:", job.id)
    print("Next run:", job.next_run_time)
else:
    print("\nScheduler test failed.")

scheduler.shutdown()