"""
app/tasks/scan_tasks.py
========================
The Celery task a worker process runs to analyze a stored upload.
Deliberately thin -- all real logic lives in app/services/scan_pipeline.py
(shared with the synchronous fallback in app/api/v1/scan.py). This file's
only job is Celery plumbing: get its own DB session (workers don't share
FastAPI's request-scoped one), look up the row, hand off, close the
session.
"""

from __future__ import annotations

import logging
import uuid

from app.core.celery_app import celery_app
from app.core.database import SessionLocal
from app.models.scan import ScanResult
from app.services.scan_pipeline import run_analysis

logger = logging.getLogger("aegis.tasks.scan")


@celery_app.task(name="scan.run_analysis", bind=True, max_retries=1, default_retry_delay=5)
def run_scan_analysis_task(self, scan_id: str, stored_path: str) -> str:
    db = SessionLocal()
    try:
        scan = db.query(ScanResult).filter(ScanResult.id == uuid.UUID(scan_id)).first()
        if scan is None:
            logger.error("Celery task got scan_id %s but no such row exists", scan_id)
            return "not_found"

        run_analysis(scan, stored_path, db)
        return scan.status
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unhandled error running scan task for %s", scan_id)
        try:
            self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            # Best-effort: mark the row failed so it doesn't sit at
            # "processing" forever if the retry budget is exhausted.
            scan = db.query(ScanResult).filter(ScanResult.id == uuid.UUID(scan_id)).first()
            if scan is not None and scan.status == "processing":
                scan.status = "failed"
                scan.static_analysis = {"error": f"Task failed after retries: {exc}"}
                db.commit()
        return "failed"
    finally:
        db.close()
