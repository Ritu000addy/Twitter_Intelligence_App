from apscheduler.schedulers.background import BackgroundScheduler
from backend.collectors.static_scraper import save_scraped_website

scheduler = BackgroundScheduler()


def schedule_website_check(url, topic, interval_minutes=15):
    job_id = f"website_{url}"

    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)

    scheduler.add_job(
        save_scraped_website,
        trigger="interval",
        minutes=interval_minutes,
        args=[url, topic],
        id=job_id,
        max_instances=1,
        coalesce=True
    )

    if not scheduler.running:
        scheduler.start()

    print(
        f"Scheduled website monitoring every "
        f"{interval_minutes} minutes: {url}"
    )