import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Report(Base):
    """
    Reserved for a future server-side archival feature (e.g. "save every
    generated report to disk for compliance"). PDF report generation
    today happens entirely client-side, on-demand, from data the
    frontend already has (frontend/src/lib/pdf-export.ts) -- no server
    round-trip needed, so this table is never actually written to yet.
    Kept in the schema (and in alembic's baseline migration) so adding
    that later is a code change, not a migration.
    """

    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("scan_results.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    file_path = Column(String(500), nullable=True)
    generated_at = Column(DateTime(timezone=True), server_default=func.now())

    scan = relationship("ScanResult", back_populates="report")
