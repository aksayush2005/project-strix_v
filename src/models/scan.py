from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin


class ScanJob(TimestampMixin, Base):
    __tablename__ = "scan_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    priority: Mapped[str] = mapped_column(String(16), default="normal")
    targets: Mapped[list[str]] = mapped_column(JSON, default=list)
    requested_by: Mapped[str] = mapped_column(String(255), default="system")
    orchestration_state: Mapped[dict] = mapped_column(JSON, default=dict)

    asset = relationship("Asset", back_populates="scan_jobs")
    observations = relationship("ScanObservation", back_populates="scan_job", cascade="all, delete-orphan")


class ScanObservation(TimestampMixin, Base):
    __tablename__ = "scan_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scan_job_id: Mapped[int] = mapped_column(ForeignKey("scan_jobs.id"), index=True)
    platform: Mapped[str] = mapped_column(String(64), index=True)
    source_reference: Mapped[str] = mapped_column(String(500))
    similarity_score: Mapped[float] = mapped_column(Float)
    watermark_match_score: Mapped[float] = mapped_column(Float)
    ocr_overlap_score: Mapped[float] = mapped_column(Float)
    evidence_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    snippet_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    scan_job = relationship("ScanJob", back_populates="observations")
