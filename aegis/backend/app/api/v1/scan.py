"""
app/api/v1/scan.py
===================
Malware detection engine endpoints.

POST /api/v1/scan/upload
    Accepts a file upload, validates + stores it securely, and either:
      * returns an already-completed analysis instantly if this exact
        file content (by SHA256) was scanned before (see
        app/services/scan_pipeline.find_cached_completed_scan), or
      * creates a ScanResult row and hands the analysis off to a Celery
        worker (app/tasks/scan_tasks.py) so the request returns
        immediately instead of blocking on a potentially slow parse. If
        no worker is reachable (Redis down, no worker process running --
        e.g. a bare `uvicorn app.main:app` dev setup with no
        docker-compose), it falls back to running the same pipeline
        inline, synchronously, so the API keeps working either way.
    Poll GET /scan/{id} for status.

GET /api/v1/scan/{scan_id}
    Returns a scan's current state (owner or admin only) -- status is
    "processing" until the worker (or the inline fallback) finishes.

GET /api/v1/scan/
    Paginated scan history for the current user.

The heavy lifting (feature extraction, YARA, prediction, risk scoring)
lives in ml/ and app/services/scan_pipeline.py -- this file's job is
upload handling, dispatch, auth, and persistence, not analysis logic.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models.scan import ScanResult
from app.models.user import User
from app.schemas.scan import ScanDetailOut, ScanListOut, ScanResultOut
from app.services.file_storage import delete_stored_file, save_upload_file
from app.services.scan_pipeline import (
    clone_cached_analysis,
    find_cached_completed_scan,
    run_analysis,
)
from app.services.email_service import send_scan_complete_notification
from app.tasks.scan_tasks import run_scan_analysis_task
from ml.feature_extractor import compute_hashes

logger = logging.getLogger("aegis.api.scan")

router = APIRouter(prefix="/scan", tags=["Malware Detection"])

# Keys inside ScanResult.static_analysis that get promoted to their own
# fields on ScanDetailOut instead of staying nested -- see _row_to_detail.
_PROMOTED_KEYS = {"prediction_method", "class_probabilities", "mitre_attack", "recommended_action", "ai_explanation"}


def _row_to_detail(row: ScanResult) -> ScanDetailOut:
    sa = dict(row.static_analysis or {})
    promoted = {k: sa.pop(k, None) for k in _PROMOTED_KEYS}
    return ScanDetailOut(
        id=row.id,
        file_name=row.file_name,
        file_type=row.file_type,
        file_size_bytes=row.file_size_bytes,
        md5=row.md5,
        sha1=row.sha1,
        sha256=row.sha256,
        entropy=row.entropy,
        predicted_family=row.predicted_family,
        confidence_score=row.confidence_score,
        risk_level=row.risk_level,
        status=row.status,
        created_at=row.created_at,
        prediction_method=promoted.get("prediction_method") or "unknown",
        class_probabilities=promoted.get("class_probabilities"),
        yara_matches=row.yara_matches or [],
        suspicious_apis=row.suspicious_apis or [],
        static_analysis=sa,
        mitre_attack=promoted.get("mitre_attack") or [],
        recommended_action=promoted.get("recommended_action") or "",
        ai_explanation=promoted.get("ai_explanation") or "",
    )


@router.post("/upload", response_model=ScanResultOut, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(settings.RATE_LIMIT_UPLOAD)
async def upload_and_scan(
    request: Request,  # required positionally by slowapi's decorator; see app/core/rate_limit.py
    response: Response,  # required by slowapi to attach X-RateLimit-* headers; see app/core/rate_limit.py
    file: Annotated[UploadFile, File(description="The file to scan (PE executable, script, document, or archive).")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    request_id = getattr(request.state, "request_id", "unknown")
    logger.info(
        "Upload received [%s]: user=%s filename=%r content_type=%r",
        request_id, current_user.id, file.filename, file.content_type,
    )

    # 1. Validate + store the file (raises 400/413 on bad input; nothing
    #    partial is left on disk if this fails).
    stored = await save_upload_file(file)
    logger.info(
        "Upload stored [%s]: path=%s size=%d bytes", request_id, stored.stored_path, stored.size_bytes,
    )

    # 2. Cache check: has this exact file content already been analyzed?
    #    Hashing is cheap relative to full static analysis (PE parsing,
    #    YARA, classification) -- worth doing up front even though it
    #    means reading the file once here and again in run_analysis.
    try:
        sha256 = compute_hashes(Path(stored.stored_path).read_bytes())["sha256"]
        cached = find_cached_completed_scan(sha256, db)
    except Exception as exc:
        logger.exception("Failed while hashing/cache-lookup for stored upload %s [%s]", stored.stored_path, request_id)
        delete_stored_file(stored.stored_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process the uploaded file before analysis: {exc}",
        ) from exc

    if cached is not None:
        scan = ScanResult(
            id=uuid.uuid4(),
            user_id=current_user.id,
            file_name=stored.original_filename,
            file_size_bytes=stored.size_bytes,
            status="processing",
        )
        clone_cached_analysis(scan, cached)
        # No need to keep a second on-disk copy of bytes we already have
        # an analysis for -- point at the existing file instead.
        delete_stored_file(stored.stored_path)
        scan.stored_path = cached.stored_path
        db.add(scan)
        db.commit()
        db.refresh(scan)
        logger.info("Scan %s served from cache (sha256=%s, cached from %s) [%s]", scan.id, sha256, cached.id, request_id)

        if scan.risk_level in ("high", "critical"):
            try:
                send_scan_complete_notification(scan)
            except Exception:  # noqa: BLE001 -- notification failures must never affect the scan result.
                logger.exception("Failed to send scan-complete notification for cached scan %s", scan.id)

        return scan

    # 3. Create the DB row up front so there's an audit trail even if
    #    analysis blows up on a malformed/adversarial sample, and so the
    #    response has an id to poll immediately.
    scan = ScanResult(
        id=uuid.uuid4(),
        user_id=current_user.id,
        file_name=stored.original_filename,
        file_size_bytes=stored.size_bytes,
        stored_path=str(stored.stored_path),
        status="processing",
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)
    logger.info("Scan row %s created [%s]; dispatching for analysis", scan.id, request_id)

    # 4. Hand off to a worker; degrade to inline execution if that's not
    #    possible right now (see module docstring).
    try:
        run_scan_analysis_task.delay(str(scan.id), str(stored.stored_path))
        logger.info("Scan %s dispatched to Celery [%s]", scan.id, request_id)
    except Exception as exc:  # noqa: BLE001 -- broker down, misconfigured, etc.
        logger.warning("Celery dispatch failed for scan %s [%s] (%s); running inline instead.", scan.id, request_id, exc)
        try:
            run_analysis(scan, stored.stored_path, db)
        except Exception as inline_exc:
            # run_analysis already tries hard to at least persist a
            # "failed" row (see app/services/scan_pipeline.py) -- reaching
            # here means even THAT didn't work, most likely a database
            # that's unreachable or badly out of sync (see the schema
            # check at GET /health/ready). The upload itself did succeed
            # and the row exists with id=scan.id, so say so explicitly
            # instead of a bare failure.
            logger.exception("Inline analysis fallback failed for scan %s [%s]", scan.id, request_id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=(
                    f"The file was uploaded and stored (scan id: {scan.id}), but analysis could not be "
                    "completed or recorded. This usually means the database or Celery/Redis connection is "
                    f"misconfigured -- check the backend logs for request {request_id} for the exact error, "
                    "and GET /health/ready for a dependency-by-dependency status."
                ),
            ) from inline_exc

    return scan


@router.get("/{scan_id}", response_model=ScanDetailOut)
def get_scan(
    scan_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    scan = db.query(ScanResult).filter(ScanResult.id == scan_id).first()
    if scan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan not found")
    if scan.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this scan")
    return _row_to_detail(scan)


@router.get("/", response_model=ScanListOut)
def list_scans(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    query = db.query(ScanResult).filter(ScanResult.user_id == current_user.id)
    total = query.count()
    rows = (
        query.order_by(ScanResult.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return ScanListOut(
        items=[ScanResultOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
