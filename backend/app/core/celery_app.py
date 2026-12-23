"""Celery application configuration for background tasks.

Uses Redis as the message broker and result backend.
Configuration is driven by environment variables with sensible defaults.
"""

from __future__ import annotations

import os

from celery import Celery  # type: ignore[import-untyped]

# Broker and result backend default to Redis on localhost
BROKER_URL = os.getenv("ECHO_CELERY_BROKER_URL", "redis://localhost:6379/0")
RESULT_BACKEND = os.getenv("ECHO_CELERY_RESULT_BACKEND", "redis://localhost:6379/0")

celery_app = Celery(
    "echo_seo",
    broker=BROKER_URL,
    backend=RESULT_BACKEND,
    include=["app.workers.competitor_crawler", "app.workers.monitoring_worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes max per task
    worker_prefetch_multiplier=1,
    result_expires=3600,  # results expire after 1 hour
)

# Beat schedule for periodic tasks
celery_app.conf.beat_schedule = {
    "crawl-competitors-weekly": {
        "task": "app.workers.competitor_crawler.crawl_all_competitors",
        "schedule": 604800.0,  # every 7 days
        "options": {"queue": "default"},
    },
    "run-due-schedules-hourly": {
        "task": "app.workers.monitoring_worker.run_due_schedules",
        "schedule": 3600.0,  # every hour
        "options": {"queue": "default"},
    },
}

__all__ = ["celery_app"]
