"""
app/api/v1/admin.py
=====================
Admin-only endpoints: user management and system-wide visibility into
scans, gated behind app.api.deps.get_current_admin_user (role == "admin")
on every route in this router -- there is no partial/soft admin access
here, it's all-or-nothing by design, matching the single `role` column on
User (see database.sql / alembic/versions/0001_baseline_schema.py).

No user can promote themselves to admin through the API -- the first
admin has to be created directly in the database (see README's
"Creating the first admin user" section) or granted by an existing admin
through PATCH /admin/users/{id}.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.database import get_db
from app.models.scan import ScanResult
from app.models.user import User
from app.schemas.admin import (
    AdminScanListOut,
    AdminStatsOut,
    AdminUserListOut,
    AdminUserOut,
    AdminUserUpdate,
)
from app.schemas.scan import ScanResultOut
from app.core.config import settings
from ml.model_loader import is_model_available

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(get_current_admin_user)],
)


@router.get("/users", response_model=AdminUserListOut)
def list_users(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    scan_counts = dict(
        db.query(ScanResult.user_id, func.count(ScanResult.id)).group_by(ScanResult.user_id).all()
    )
    total = db.query(User).count()
    rows = (
        db.query(User)
        .order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        AdminUserOut.model_validate(
            {**row.__dict__, "scan_count": scan_counts.get(row.id, 0)}
        )
        for row in rows
    ]
    return AdminUserListOut(items=items, total=total, page=page, page_size=page_size)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: uuid.UUID,
    body: AdminUserUpdate,
    current_admin: Annotated[User, Depends(get_current_admin_user)],
    db: Annotated[Session, Depends(get_db)],
):
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user.id == current_admin.id and (
        (body.role is not None and body.role != "admin") or body.is_active is False
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can't demote or deactivate your own admin account.",
        )

    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active

    db.commit()
    db.refresh(user)
    scan_count = db.query(ScanResult).filter(ScanResult.user_id == user.id).count()
    return AdminUserOut.model_validate({**user.__dict__, "scan_count": scan_count})


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID,
    current_admin: Annotated[User, Depends(get_current_admin_user)],
    db: Annotated[Session, Depends(get_db)],
):
    if user_id == current_admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You can't delete your own account.")
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    db.delete(user)  # cascades to their scans (ondelete="CASCADE") and reports
    db.commit()


@router.get("/scans", response_model=AdminScanListOut)
def list_all_scans(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    risk_level: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
):
    query = db.query(ScanResult)
    if risk_level:
        query = query.filter(ScanResult.risk_level == risk_level)
    if status_filter:
        query = query.filter(ScanResult.status == status_filter)

    total = query.count()
    rows = (
        query.order_by(ScanResult.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return AdminScanListOut(
        items=[ScanResultOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=AdminStatsOut)
def system_stats(db: Annotated[Session, Depends(get_db)]):
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active.is_(True)).count()
    admin_users = db.query(User).filter(User.role == "admin").count()
    total_scans = db.query(ScanResult).count()

    since = datetime.now(timezone.utc) - timedelta(hours=24)
    scans_last_24h = db.query(ScanResult).filter(ScanResult.created_at >= since).count()

    def _counts(column) -> dict[str, int]:
        rows = db.query(column, func.count(ScanResult.id)).group_by(column).all()
        return {str(k): v for k, v in rows if k is not None}

    return AdminStatsOut(
        total_users=total_users,
        active_users=active_users,
        admin_users=admin_users,
        total_scans=total_scans,
        scans_last_24h=scans_last_24h,
        scans_by_status=_counts(ScanResult.status),
        scans_by_risk_level=_counts(ScanResult.risk_level),
        scans_by_family=_counts(ScanResult.predicted_family),
        rate_limiting_enabled=settings.RATE_LIMIT_ENABLED,
        ml_model_loaded=is_model_available(),
    )
