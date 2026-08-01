"""
app/core/celery_app.py
=======================
Celery application used to run the static-analysis pipeline off the
request thread. Broker and result backend both point at Redis (already a
dependency for Phase 4 rate limiting, so no extra infra beyond what's
already in docker-compose.yml).

Run a worker with:

    celery -A app.core.celery_app worker --loglevel=info

(docker-compose.yml's `celery_worker` service does exactly this.)

If no worker is running -- or Redis itself is unreachable -- this is not
a hard dependency for the API to function: app/api/v1/scan.py catches the
dispatch failure and falls back to running the pipeline inline,
synchronously, in the request. Background scanning is strictly an
optimization (don't block the request thread on a slow parse), not a
requirement to get a working demo running.
"""

from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "aegis_ai",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.scan_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # A hung parse on an adversarial/malformed sample shouldn't be able to
    # wedge a worker forever -- hard-kill and retry once.
    task_time_limit=120,
    task_soft_time_limit=100,
    worker_max_tasks_per_child=200,
    # Fail fast at dispatch time (in the web process) instead of hanging
    # the request for the default multi-second retry/backoff if Redis is
    # down -- app/api/v1/scan.py relies on this to trigger its fallback.
    broker_connection_timeout=2,
    broker_connection_retry_on_startup=False,
)
