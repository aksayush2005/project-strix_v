from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin


class StreamEvent(TimestampMixin, Base):
    __tablename__ = "stream_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    event_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    sport: Mapped[str] = mapped_column(String(64))
    competition: Mapped[str] = mapped_column(String(128))
    home_team: Mapped[str] = mapped_column(String(128))
    away_team: Mapped[str] = mapped_column(String(128))
    start_time: Mapped[str] = mapped_column(String(64))
    end_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rights_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="scheduled")

    asset = relationship("Asset")
    sessions = relationship("StreamSession", back_populates="event", cascade="all, delete-orphan")
    scans = relationship("RebroadcastScan", back_populates="event", cascade="all, delete-orphan")


class StreamSession(TimestampMixin, Base):
    __tablename__ = "stream_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("stream_events.id"), index=True)
    session_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    manifest_url: Mapped[str] = mapped_column(String(1000))
    manifest_type: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(32), default="active")
    last_manifest_etag: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_manifest_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    latest_sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    drm_protected: Mapped[bool] = mapped_column(Boolean, default=False)
    session_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    event = relationship("StreamEvent", back_populates="sessions")
    segments = relationship("StreamSegment", back_populates="session", cascade="all, delete-orphan")


class StreamSegment(TimestampMixin, Base):
    __tablename__ = "stream_segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("stream_sessions.id"), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer, index=True)
    segment_url: Mapped[str] = mapped_column(String(1000))
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    byte_range: Mapped[str | None] = mapped_column(String(128), nullable=True)
    codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fingerprint_hint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    segment_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    session = relationship("StreamSession", back_populates="segments")


class RebroadcastScan(TimestampMixin, Base):
    __tablename__ = "rebroadcast_scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("stream_events.id"), index=True)
    target_url: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    findings_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    scan_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    event = relationship("StreamEvent", back_populates="scans")
    candidates = relationship("RebroadcastCandidate", back_populates="scan", cascade="all, delete-orphan")


class RebroadcastCandidate(TimestampMixin, Base):
    __tablename__ = "rebroadcast_candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scan_id: Mapped[int] = mapped_column(ForeignKey("rebroadcast_scans.id"), index=True)
    url: Mapped[str] = mapped_column(String(1000))
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    indicator: Mapped[str] = mapped_column(String(64))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)

    scan = relationship("RebroadcastScan", back_populates="candidates")
