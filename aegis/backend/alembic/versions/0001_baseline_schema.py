"""baseline schema (users, scan_results, reports)

This is the first migration for this project -- there is no earlier
production schema to reconcile, so it's a single baseline reflecting the
models as they exist today (including scan_results.stored_path, added
alongside Phase 4's background-scanning worker). Going forward, generate
new migrations instead of hand-editing this one:

    alembic revision --autogenerate -m "add whatever_column to whatever_table"

Then read the generated file before running `alembic upgrade head` --
autogenerate is a draft, not a guarantee (it won't catch renamed columns,
CHECK constraints, or some index changes correctly).

Revision ID: 0001
Revises:
Create Date: 2026-07-23

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("username", sa.String(100), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column("role", sa.String(20), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "scan_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_name", sa.String(500), nullable=False),
        sa.Column("file_type", sa.String(50), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger, nullable=True),
        sa.Column("stored_path", sa.String(500), nullable=True),
        sa.Column("md5", sa.String(32), nullable=True),
        sa.Column("sha1", sa.String(40), nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("entropy", sa.Float, nullable=True),
        sa.Column("predicted_family", sa.String(100), nullable=True),
        sa.Column("confidence_score", sa.Float, nullable=True),
        sa.Column("risk_level", sa.String(20), nullable=True),
        sa.Column("yara_matches", postgresql.JSONB, nullable=True),
        sa.Column("suspicious_apis", postgresql.JSONB, nullable=True),
        sa.Column("static_analysis", postgresql.JSONB, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("risk_level IN ('benign','low','medium','high','critical')", name="ck_scan_results_risk_level"),
        sa.CheckConstraint("status IN ('pending','processing','completed','failed')", name="ck_scan_results_status"),
    )
    op.create_index("ix_scan_results_user_id", "scan_results", ["user_id"])
    op.create_index("ix_scan_results_sha256", "scan_results", ["sha256"])
    op.create_index("ix_scan_results_status", "scan_results", ["status"])

    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("scan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("scan_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_reports_scan_id", "reports", ["scan_id"], unique=True)


def downgrade() -> None:
    op.drop_table("reports")
    op.drop_index("ix_scan_results_status", table_name="scan_results")
    op.drop_index("ix_scan_results_sha256", table_name="scan_results")
    op.drop_index("ix_scan_results_user_id", table_name="scan_results")
    op.drop_table("scan_results")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
