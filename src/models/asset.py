from sqlalchemy import JSON, Float, Integer, String, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime

from src.models.base import Base, TimestampMixin


class Asset(TimestampMixin, Base):
    """
    Registered protected media asset with ownership metadata, fingerprints,
    and allowed distribution channels.
    
    Implements the Ingestion Layer (registration) and Protection Layer
    (watermarking + fingerprinting) from the AegisGuard++ architecture.
    """
    __tablename__ = "assets"

    # Identity
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    rights_owner: Mapped[str] = mapped_column(String(255))
    
    # Multi-tenant: organization/company owning this asset
    organization_id: Mapped[str] = mapped_column(String(64), index=True, default="default")
    
    # Context
    event: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_type: Mapped[str] = mapped_column(String(64))
    
    # Rights & Distribution
    allowed_channels: Mapped[list] = mapped_column(JSON, default=list)
    partner_allowlist: Mapped[list] = mapped_column(JSON, default=list)
    
    # Protection
    watermark_profile: Mapped[str] = mapped_column(String(64))
    watermark_strength: Mapped[float] = mapped_column(Float, default=0.8)
    watermark_embedded: Mapped[bool] = mapped_column(default=False)
    
    # Fingerprints (multimodal)
    fingerprint_vector: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    ocr_signatures: Mapped[dict] = mapped_column(JSON, default=dict)
    audio_fingerprint: Mapped[str | None] = mapped_column(String(500), nullable=True)
    
    # Status & Verification
    status: Mapped[str] = mapped_column(String(32), default="protected")
    verification_status: Mapped[str] = mapped_column(String(32), default="pending")
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    # Additional metadata
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    scan_jobs = relationship("ScanJob", back_populates="asset")
    incidents = relationship("Incident", back_populates="asset")
