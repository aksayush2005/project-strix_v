from datetime import datetime

from pydantic import BaseModel


class EvidenceRead(BaseModel):
    id: int
    evidence_type: str
    location: str
    confidence: float
    payload: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentRead(BaseModel):
    id: int
    asset_id: int
    scan_job_id: int | None = None
    status: str
    infringement_confidence: float
    urgency_score: float
    attack_type: str
    attribution_hypothesis: str | None = None
    summary: str
    decision_payload: dict
    evidence_items: list[EvidenceRead] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IncidentResponseAction(BaseModel):
    incident_id: int
    action: str
    include_evidence: bool = True
    notes: str | None = None


class ResponseActionRead(BaseModel):
    id: int
    incident_id: int
    action_type: str
    status: str
    executor: str
    response_payload: dict
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
