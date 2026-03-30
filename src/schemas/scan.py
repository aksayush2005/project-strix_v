from datetime import datetime

from pydantic import BaseModel, Field


class ScanJobCreate(BaseModel):
    asset_id: int
    targets: list[str] = Field(default_factory=lambda: ["web", "telegram", "discord"])
    priority: str = "high"
    requested_by: str = "system"


class ScanJobRead(ScanJobCreate):
    id: int
    status: str
    orchestration_state: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ScanObservationRead(BaseModel):
    id: int
    scan_job_id: int
    platform: str
    source_reference: str
    similarity_score: float
    watermark_match_score: float
    ocr_overlap_score: float
    evidence_payload: dict
    snippet_text: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
