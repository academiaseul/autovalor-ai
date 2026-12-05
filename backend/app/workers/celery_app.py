"""Celery app + beat schedule. Each source runs on its own cadence; the pipeline is incremental."""
from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

app = Celery("autovalor", broker=get_settings().redis_url, backend=get_settings().redis_url)
app.conf.update(task_acks_late=True, worker_prefetch_multiplier=1, timezone="America/Santiago",
                task_default_queue="default",
                task_routes={"app.workers.tasks.ingest_source": {"queue": "ingest"}})
app.conf.beat_schedule = {
    "demo_a": {"task": "app.workers.tasks.ingest_source", "schedule": crontab(minute="*/30"), "args": ["demo_a"]},
    "demo_b": {"task": "app.workers.tasks.ingest_source", "schedule": crontab(minute="10", hour="*/2"), "args": ["demo_b"]},
    "demo_c": {"task": "app.workers.tasks.ingest_source", "schedule": crontab(minute="20", hour="*/6"), "args": ["demo_c"]},
    "dq": {"task": "app.workers.tasks.quality", "schedule": crontab(minute="45")},
}
app.autodiscover_tasks(["app.workers"])
