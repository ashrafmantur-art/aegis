"""
app/services/scan_pipeline.py
==============================
The actual "run static analysis on a stored file and fill in a ScanResult
row" logic, extracted out of app/api/v1/scan.py so there is exactly one
implementation shared by both:

  * app/tasks/scan_tasks.py  -- the Celery background task (normal path)
  * app/api/v1/scan.py       -- an inline synchronous fallback, used only
                                 if dispatching to Celery fails (e.g. no
                                 worker running / Redis unreachable in a
                                 bare `uvicorn app.main:app` dev setup)

Keeping this in one place means the two execution paths can never quietly
drift apart on what "analyzing a file" actually does.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.scan import ScanResult
from app.services import risk_engine, yara_engine
from app.services.email_service import send_scan_complete_notification
from ml.explain import build_ai_explanation
from ml.feature_extractor import extract_static_features
from ml.predict import predict

logger = logging.getLogger("aegis.scan_pipeline")


def find_cached_completed_scan(sha256: str, db: Session) -> ScanResult | None:
    """
    Hash-based dedup cache (the "Caching" Phase 4 item -- Redis already
    backs Celery and rate limiting; this uses the database's own sha256
    index instead of a second cache layer, since the cached object here
    *is* a full row we'd otherwise query for anyway).

    The analysis result of a file depends only on its bytes, not on who
    uploaded it or when -- so this looks up *any* user's prior completed
    scan of the same content, the same way public multi-scanners show an
    instant result for a hash they've already seen. Only "completed" rows
    qualify; a "failed" analysis is not something we want to silently
    replay onto a new upload.
    """
    return (
        db.query(ScanResult)
        .filter(ScanResult.sha256 == sha256, ScanResult.status == "completed")
        .order_by(ScanResult.created_at.desc())
        .first()
    )


def clone_cached_analysis(scan: ScanResult, cached: ScanResult) -> None:
    """Copies a cached scan's analysis fields onto a new, not-yet-analyzed row."""
    scan.file_type = cached.file_type
    scan.md5 = cached.md5
    scan.sha1 = cached.sha1
    scan.sha256 = cached.sha256
    scan.entropy = cached.entropy
    scan.predicted_family = cached.predicted_family
    scan.confidence_score = cached.confidence_score
    scan.risk_level = cached.risk_level
    scan.yara_matches = cached.yara_matches
    scan.suspicious_apis = cached.suspicious_apis
    scan.static_analysis = dict(cached.static_analysis or {})
    scan.status = "completed"
    scan.completed_at = datetime.now(timezone.utc)


def run_analysis(scan: ScanResult, stored_path: str | Path, db: Session) -> ScanResult:
    """
    Runs the full pipeline (feature extraction -> YARA -> classification ->
    risk scoring) against `stored_path`, mutates `scan` in place, commits,
    and returns it. `scan` must already be persisted (has an id).
    """
    logger.info("Analysis starting for scan %s (path=%s)", scan.id, stored_path)
    try:
        path = Path(stored_path)
        features = extract_static_features(str(path))
        logger.debug(
            "scan %s: extracted features (file_type=%r, is_pe=%s, entropy=%s, errors=%s)",
            scan.id, features.file_type, features.is_pe, features.entropy, features.errors,
        )

        raw_bytes = path.read_bytes()
        yara_matches = yara_engine.scan_bytes(raw_bytes)
        logger.debug("scan %s: %d YARA rule(s) matched", scan.id, len(yara_matches))

        prediction = predict(features)
        logger.debug(
            "scan %s: predicted family=%r confidence=%s method=%s",
            scan.id, prediction.family, prediction.confidence, prediction.method,
        )

        risk = risk_engine.assess_risk(features, prediction, yara_matches)
        ai_explanation = build_ai_explanation(features, prediction, yara_matches, risk)

        scan.file_type = features.file_type[:50] if features.file_type else None
        scan.md5 = features.hashes["md5"]
        scan.sha1 = features.hashes["sha1"]
        scan.sha256 = features.hashes["sha256"]
        scan.entropy = features.entropy
        scan.predicted_family = prediction.family
        scan.confidence_score = prediction.confidence
        scan.risk_level = risk["risk_level"]
        scan.yara_matches = yara_matches
        scan.suspicious_apis = features.suspicious_apis
        scan.static_analysis = {
            "pe": features.pe,
            "strings": features.strings,
            "packing_indicators": features.packing_indicators,
            "parser_warnings": features.errors,
            "prediction_method": prediction.method,
            "model_name": prediction.model_name,
            "class_probabilities": prediction.class_probabilities,
            "mitre_attack": risk["mitre_attack"],
            "recommended_action": risk["recommended_action"],
            "ai_explanation": ai_explanation,
        }
        scan.status = "completed"
        logger.info(
            "Analysis completed for scan %s: family=%s risk=%s confidence=%s",
            scan.id, scan.predicted_family, scan.risk_level, scan.confidence_score,
        )

    except Exception as exc:  # noqa: BLE001 -- deliberately broad: a malformed/
        # adversarial sample can raise almost anything out of pefile/lief/yara,
        # and we always want a "failed" row + audit trail, never a 500 with
        # nothing recorded.
        logger.exception("Analysis failed for scan %s", scan.id)
        scan.status = "failed"
        scan.static_analysis = {"error": f"{type(exc).__name__}: {exc}"}

    scan.completed_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(scan)
    except Exception:
        # This is the failure mode that used to escape as a bare, opaque
        # 500 on the *original* upload request (when reached via the
        # inline fallback in app/api/v1/scan.py): analysis succeeded, but
        # persisting the result didn't -- e.g. a stale schema missing a
        # column (see app/main.py's /health/ready schema check), or the
        # DB connection dropping mid-request. Roll back, log the real
        # cause, and try once more with a minimal payload so the row at
        # least ends up "failed" with a useful message instead of stuck
        # at "processing" forever.
        logger.exception("Failed to persist analysis result for scan %s; rolling back", scan.id)
        db.rollback()
        try:
            scan.status = "failed"
            scan.static_analysis = {
                "error": "Analysis completed but the result could not be saved to the database. "
                "Check the backend logs for this scan id for the underlying database error."
            }
            scan.completed_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(scan)
        except Exception:
            logger.exception("Secondary commit also failed for scan %s; giving up on persistence", scan.id)
            db.rollback()
            raise  # let the caller (Celery's retry logic, or scan.py's fallback) decide what to do

    if scan.status == "completed" and scan.risk_level in ("high", "critical"):
        try:
            send_scan_complete_notification(scan)
        except Exception:  # noqa: BLE001 -- notification failures must never
            # affect the scan result itself.
            logger.exception("Failed to send scan-complete notification for %s", scan.id)

    return scan
