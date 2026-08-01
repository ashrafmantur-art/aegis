import uuid

from sqlalchemy import BigInteger, Column, DateTime, Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class ScanResult(Base):
    __tablename__ = "scan_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    file_name = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=True)
    file_size_bytes = Column(BigInteger, nullable=True)
    stored_path = Column(String(500), nullable=True)  # on-disk path; read by the Celery worker

    md5 = Column(String(32), nullable=True)
    sha1 = Column(String(40), nullable=True)
    sha256 = Column(String(64), nullable=True, index=True)
    entropy = Column(Float, nullable=True)

    predicted_family = Column(String(100), nullable=True)
    confidence_score = Column(Float, nullable=True)
    risk_level = Column(String(20), nullable=True)

    yara_matches = Column(JSONB, nullable=True)
    suspicious_apis = Column(JSONB, nullable=True)
    static_analysis = Column(JSONB, nullable=True)

    status = Column(String(20), nullable=False, default="pending", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    owner = relationship("User", back_populates="scans")
    report = relationship("Report", back_populates="scan", uselist=False, cascade="all, delete-orphan")
