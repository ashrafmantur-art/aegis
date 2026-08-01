"""
app/schemas/admin.py
=====================
Response/request shapes specific to the admin panel (app/api/v1/admin.py).
Kept separate from schemas/user.py and schemas/scan.py because these views
intentionally expose more than a regular user ever sees about their own
account (every user, every scan, system-wide aggregates) -- mixing that
into the regular schemas risks accidentally over-exposing a field on a
non-admin endpoint later.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.scan import ScanResultOut


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    username: str
    full_name: str | None
    role: str
    is_active: bool
    created_at: datetime
    scan_count: int = 0


class AdminUserListOut(BaseModel):
    items: list[AdminUserOut]
    total: int
    page: int
    page_size: int


class AdminUserUpdate(BaseModel):
    """All fields optional -- PATCH semantics, only supplied fields change."""

    role: str | None = Field(default=None, pattern="^(user|admin)$")
    is_active: bool | None = None


class AdminScanListOut(BaseModel):
    items: list[ScanResultOut]
    total: int
    page: int
    page_size: int


class AdminStatsOut(BaseModel):
    total_users: int
    active_users: int
    admin_users: int
    total_scans: int
    scans_last_24h: int
    scans_by_status: dict[str, int]
    scans_by_risk_level: dict[str, int]
    scans_by_family: dict[str, int]
    rate_limiting_enabled: bool
    ml_model_loaded: bool
