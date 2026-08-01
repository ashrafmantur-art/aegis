import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ScanResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    file_name: str
    file_type: str | None
    file_size_bytes: int | None
    md5: str | None
    sha1: str | None
    sha256: str | None
    entropy: float | None
    predicted_family: str | None
    confidence_score: float | None
    risk_level: str | None
    status: str
    created_at: datetime


class MitreTechniqueOut(BaseModel):
    id: str
    name: str


class ScanDetailOut(BaseModel):
    """Full report returned by POST /scan/upload and GET /scan/{id}.

    Mirrors exactly what app/api/v1/scan.py:_row_to_detail builds from a
    ScanResult row -- the "promoted" keys (prediction_method,
    class_probabilities, mitre_attack, recommended_action) are pulled out
    of the raw static_analysis JSONB blob so the API contract is explicit
    and typed instead of "whatever happens to be in the JSON column".
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    file_name: str
    file_type: str | None
    file_size_bytes: int | None
    md5: str | None
    sha1: str | None
    sha256: str | None
    entropy: float | None
    predicted_family: str | None
    confidence_score: float | None
    risk_level: str | None
    status: str
    created_at: datetime

    prediction_method: str
    class_probabilities: dict[str, float] | None = None
    yara_matches: list[dict[str, Any]] = []
    suspicious_apis: list[dict[str, str]] = []
    static_analysis: dict[str, Any] = {}
    mitre_attack: list[MitreTechniqueOut] = []
    recommended_action: str = ""
    ai_explanation: str = ""


class ScanListOut(BaseModel):
    items: list[ScanResultOut]
    total: int
    page: int
    page_size: int
