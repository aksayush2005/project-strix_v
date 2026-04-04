from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel


# ──────────────────────────────────────────────────────────────────────────────
# Evidence Schemas
# ──────────────────────────────────────────────────────────────────────────────

class EvidenceCreate(BaseModel):
    """Create evidence item for an incident."""
    incident_id: int
    evidence_type: str  # visual/ocr/watermark/timing/source
    location: str
    confidence: float
    source_platform: Optional[str] = "unknown"
    payload: dict = {}
    discovery_method: Optional[str] = "scan"
    snippet_text: Optional[str] = None


class EvidenceRead(BaseModel):
    """Read evidence item."""
    id: int
    incident_id: int
    evidence_type: str
    location: str
    confidence: float
    source_platform: str
    payload: dict
    discovery_method: str
    snippet_text: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────────────────────────────────────
# Decision/Scoring Schemas
# ──────────────────────────────────────────────────────────────────────────────

class RiskSignals(BaseModel):
    """Multimodal evidence signals for risk scoring."""
    visual_similarity: float = 0.0
    ocr_overlap: float = 0.0
    watermark_score: float = 0.0
    source_trust: float = 0.0
    propagation_speed: float = 0.0
    policy_mismatch: bool = False


class DecisionOutput(BaseModel):
    """Judge Agent decision output with full scoring breakdown."""
    risk_score: float
    classification: Literal["authorized", "suspicious", "unauthorized"]
    severity: Literal["low", "medium", "high"]
    visual_component: float
    ocr_component: float
    watermark_component: float
    propagation_component: float
    trust_component: float
    attack_type: str = "unknown"
    summary: str
    attribution: Optional[str] = None
    policy_threshold: Optional[float] = None
    platforms_affected: int = 0
    total_observations: int = 0
    timestamp: datetime


class TamperingAnalysis(BaseModel):
    """Analysis of potential content tampering."""
    tampering_detected: bool
    tampering_type: Literal["none", "light", "significant"]
    edit_score: float
    confidence: float


class SourceCredibility(BaseModel):
    """Assessment of source credibility."""
    platform: str
    is_verified: bool
    account_age_days: int = 0
    is_partner: bool = False
    trust_score: float


# ──────────────────────────────────────────────────────────────────────────────
# Incident Schemas
# ──────────────────────────────────────────────────────────────────────────────

class IncidentRead(BaseModel):
    """Enhanced incident read schema with full scoring information."""
    id: int
    asset_id: int
    scan_job_id: Optional[int] = None
    
    # Classification and status
    status: str
    classification: str
    
    # Multimodal evidence signals
    visual_similarity: float
    ocr_overlap: float
    watermark_score: float
    audio_match_score: float
    
    # Risk scoring
    infringement_confidence: float
    urgency_score: float
    tamper_detected: bool
    tamper_confidence: float
    
    # Source and context
    source_trust: float
    propagation_speed: float
    policy_mismatch: bool
    
    # Attribution and analysis
    attack_type: str
    attribution_hypothesis: Optional[str] = None
    summary: str
    
    # Enforcement and review
    analyst_review: Optional[str] = None
    analyst_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    
    decision_payload: dict
    evidence_items: list[EvidenceRead] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IncidentCreate(BaseModel):
    """Create new incident from scan findings."""
    asset_id: int
    scan_job_id: Optional[int] = None
    summary: str
    visual_similarity: float = 0.0
    ocr_overlap: float = 0.0
    watermark_score: float = 0.0
    classification: str = "suspicious"


class IncidentReview(BaseModel):
    """
    Payload for POST /api/incidents/{id}/review per README spec.
    
    Analyst marks finding as authorized, suspicious, or unauthorized.
    Feeds analyst decision to Learning Agent.
    """
    status: Literal["authorized", "suspicious", "unauthorized"]
    reviewer_notes: Optional[str] = None
    confidence_adjustment: float = 0.0  # Analyst confidence delta


# ──────────────────────────────────────────────────────────────────────────────
# Response and Enforcement
# ──────────────────────────────────────────────────────────────────────────────

class IncidentResponseAction(BaseModel):
    """Queue enforcement action for incident."""
    incident_id: int
    action: str  # takedown, dmca, report, etc.
    include_evidence: bool = True
    notes: Optional[str] = None


class ResponseActionRead(BaseModel):
    """Read enforcement action."""
    id: int
    incident_id: int
    action_type: str
    status: str
    executor: str
    response_payload: dict
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────────────────────────────────────
# Learning and Feedback
# ──────────────────────────────────────────────────────────────────────────────

class AnalystFeedback(BaseModel):
    """Record analyst feedback for learning loop."""
    incident_id: int
    decision: Literal["authorized", "suspicious", "unauthorized"]
    confidence_adjustment: float = 0.0
    analyst_notes: Optional[str] = None
    revision_reason: Optional[str] = None
    outcome_observed: Optional[str] = None
    reward_signal: float = 0.0


class AnalystFeedbackRead(BaseModel):
    """Read recorded feedback."""
    id: int
    incident_id: int
    decision: str
    confidence_adjustment: float
    analyst_notes: Optional[str] = None
    revision_reason: Optional[str] = None
    outcome_observed: Optional[str] = None
    reward_signal: float
    created_at: datetime

    model_config = {"from_attributes": True}


class PolicyEvaluation(BaseModel):
    """Policy performance evaluation."""
    evaluation_timestamp: datetime
    metrics: dict
    warnings: list[str] = []
    recommendations: list[str] = []
    q_table_states: int = 0
    overall_policy_health: Literal["good", "needs_review"]
    incident_id: int
    action_type: str
    status: str
    executor: str
    response_payload: dict
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
