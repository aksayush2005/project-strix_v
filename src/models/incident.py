from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text, DateTime, func, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime

from src.models.base import Base, TimestampMixin


class Incident(TimestampMixin, Base):
    """
    Detected media misuse finding with multimodal evidence and risk scoring.
    
    Implements the Decision Layer and Response Layer from the AegisGuard++ architecture.
    Captures similarity, watermark, OCR, source trust, and propagation signals.
    """
    __tablename__ = "incidents"

    # Identity
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    scan_job_id: Mapped[int | None] = mapped_column(ForeignKey("scan_jobs.id"), nullable=True)
    
    # Multi-tenant: organization owning this incident
    organization_id: Mapped[str] = mapped_column(String(64), index=True, default="default")
    
    # Status & Classification
    status: Mapped[str] = mapped_column(String(32), default="open")
    classification: Mapped[str] = mapped_column(String(32), default="suspicious")  # authorized/suspicious/unauthorized
    
    # Multimodal Evidence Signals
    visual_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    ocr_overlap: Mapped[float] = mapped_column(Float, default=0.0)
    watermark_score: Mapped[float] = mapped_column(Float, default=0.0)
    audio_match_score: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Risk Scoring (README: misuse risk = weighted combination of signals)
    infringement_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    urgency_score: Mapped[float] = mapped_column(Float, default=0.0)
    tamper_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    tamper_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Source & Context Signals
    source_trust: Mapped[float] = mapped_column(Float, default=0.5)
    propagation_speed: Mapped[float] = mapped_column(Float, default=0.0)
    policy_mismatch: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Attribution & Analysis
    attack_type: Mapped[str] = mapped_column(String(64), default="unknown")
    attribution_hypothesis: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text)
    
    # Enforcement & Review
    analyst_review: Mapped[str | None] = mapped_column(String(32), nullable=True)
    analyst_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Decision Payload (stores full decision logic output from Judge Agent)
    decision_payload: Mapped[dict] = mapped_column(JSON, default=dict)

    asset = relationship("Asset", back_populates="incidents")
    evidence_items = relationship("Evidence", back_populates="incident", cascade="all, delete-orphan")
    actions = relationship("EnforcementAction", back_populates="incident", cascade="all, delete-orphan")
    feedback = relationship("AnalystFeedback", back_populates="incident", cascade="all, delete-orphan")


class Evidence(TimestampMixin, Base):
    """
    Individual evidence item contributing to an incident assessment.
    
    Can represent visual matches, OCR overlaps, watermark detections,
    source metadata, or timing anomalies.
    """
    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    evidence_type: Mapped[str] = mapped_column(String(64))  # visual/ocr/watermark/timing/source
    location: Mapped[str] = mapped_column(String(500))  # URL, platform, etc.
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    source_platform: Mapped[str] = mapped_column(String(64), default="unknown")
    
    # Evidence payload with detailed findings
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    
    # Traceability
    discovery_method: Mapped[str] = mapped_column(String(64), default="scan")
    snippet_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    incident = relationship("Incident", back_populates="evidence_items")


class EnforcementAction(TimestampMixin, Base):
    """
    Queued or executed enforcement action (takedown, DMCA, etc.).
    
    Part of the Response Layer: organizes evidence and supports
    enforcement workflow.
    """
    __tablename__ = "enforcement_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    action_type: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    executor: Mapped[str] = mapped_column(String(64), default="response-agent")
    response_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    incident = relationship("Incident", back_populates="actions")


class AnalystFeedback(TimestampMixin, Base):
    """
    Captures analyst review decisions for the Learning Agent.
    
    Part of the Learning Layer: feedback loop improves future
    ranking, risk scoring, and policy decisions.
    """
    __tablename__ = "analyst_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    
    # Review decision
    decision: Mapped[str] = mapped_column(String(32))  # authorized/suspicious/unauthorized
    confidence_adjustment: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Feedback details
    analyst_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    
    # Learning signal
    outcome_observed: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reward_signal: Mapped[float] = mapped_column(Float, default=0.0)

    incident = relationship("Incident", back_populates="feedback")
