import logging
import os
import sys
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from src.pipeline import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger(__name__)


def _job():
    log.info("Scheduled run started")
    try:
        docs = run_pipeline(enrich=True)
        log.info("Scheduled run complete — %d document(s) processed", len(docs))
    except Exception as e:
        log.error("Scheduled run failed: %s", e)


def start(run_now: bool = False):
    cron = os.getenv("SCHEDULE_CRON", "0 * * * *")
    scheduler = BlockingScheduler()
    scheduler.add_job(_job, CronTrigger.from_crontab(cron), id="pipeline")
    log.info("Scheduler started — cron: '%s'  (next run: %s)", cron, _next_run(scheduler))

    if run_now:
        log.info("--run-now flag set, executing immediately before schedule begins")
        _job()

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Scheduler stopped")


def _next_run(scheduler: BlockingScheduler) -> str:
    job = scheduler.get_job("pipeline")
    if job:
        from datetime import timezone
        next_time = job.trigger.get_next_fire_time(None, datetime.now(timezone.utc))
        if next_time:
            return next_time.strftime("%Y-%m-%dT%H:%M:%S %Z")
    return "unknown"


if __name__ == "__main__":
    run_now = "--run-now" in sys.argv
    start(run_now=run_now)
