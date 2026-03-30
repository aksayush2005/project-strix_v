from sqlalchemy import JSON, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin


class Asset(TimestampMixin, Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    rights_owner: Mapped[str] = mapped_column(String(255))
    source_uri: Mapped[str] = mapped_column(String(500))
    content_type: Mapped[str] = mapped_column(String(64))
    watermark_profile: Mapped[str] = mapped_column(String(64))
    watermark_strength: Mapped[float] = mapped_column(Float, default=0.8)
    status: Mapped[str] = mapped_column(String(32), default="protected")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    fingerprint_vector: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    scan_jobs = relationship("ScanJob", back_populates="asset")
    incidents = relationship("Incident", back_populates="asset")
