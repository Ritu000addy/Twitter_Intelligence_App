
from backend.collectors.scheduler import (
    schedule_active_sources,
    scheduler,
    stop_scheduler
)

total = schedule_active_sources()

print("\nScheduler test successful.")
print("Total jobs scheduled:", total)

for job in scheduler.get_jobs():
    print("Job ID:", job.id)
    print("Next run:", job.next_run_time)

stop_scheduler()
