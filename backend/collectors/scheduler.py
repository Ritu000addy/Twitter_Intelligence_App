import logging
from apscheduler.schedulers.background import BackgroundScheduler

from backend.collectors.source_registry import (
    get_sources,
    run_source_by_id
)

from backend.ai_pipeline import process_pending_posts

logging.basicConfig(level=logging.INFO)

scheduler = BackgroundScheduler()


def schedule_source_check(source):
    source_id = source["source_id"]
    source_name = source["source_name"]
    interval_minutes = source["interval_minutes"]

    job_id = f"source_{source_id}"

    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)

    scheduler.add_job(
        run_source_by_id,
        trigger="interval",
        minutes=interval_minutes,
        args=[source_id],
        id=job_id,
        max_instances=1,
        coalesce=True
    )

    print(
        f"Scheduled: {source_name} "
        f"every {interval_minutes} minutes"
    )


def schedule_ai_analysis():

    job_id = "automatic_ai_analysis"

    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)

    scheduler.add_job(
        process_pending_posts,
        trigger="interval",
        minutes=5,
        kwargs={
            "batch_size": 10,
            "delay_seconds": 5
        },
        id=job_id,
        max_instances=1,
        coalesce=True
    )

    logging.info("Automatic AI analysis scheduled every 5 minutes.")


def schedule_active_sources():
    sources = get_sources(active_only=True)

    active_job_ids = {
        f"source_{source['source_id']}"
        for source in sources
    }

    # Remove jobs for inactive or deleted sources
    for job in scheduler.get_jobs():
        if (
            job.id.startswith("source_")
            and job.id not in active_job_ids
        ):
            scheduler.remove_job(job.id)

    # Schedule or update active sources
    for source in sources:
        schedule_source_check(source)

    schedule_ai_analysis()

    if not scheduler.running:
        scheduler.start()

    print(f"Total scheduled sources: {len(sources)}")

    return len(sources)


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        print("Scheduler stopped.")
