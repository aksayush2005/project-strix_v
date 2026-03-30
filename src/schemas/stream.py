from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class StreamEventCreate(BaseModel):
    asset_id: int
    event_key: str
    title: str
    sport: str
    competition: str
    home_team: str
    away_team: str
    start_time: str
    end_time: str | None = None
    rights_metadata: dict = Field(default_factory=dict)


class StreamEventRead(StreamEventCreate):
    id: int
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StreamSessionCreate(BaseModel):
    event_id: int
    session_key: str
    manifest_url: HttpUrl
    manifest_type: str
    drm_protected: bool = False
    session_metadata: dict = Field(default_factory=dict)


class StreamSessionRead(BaseModel):
    id: int
    event_id: int
    session_key: str
    manifest_url: str
    manifest_type: str
    status: str
    last_manifest_etag: str | None = None
    last_manifest_hash: str | None = None
    latest_sequence: int | None = None
    drm_protected: bool
    session_metadata: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StreamSegmentRead(BaseModel):
    id: int
    session_id: int
    sequence_number: int
    segment_url: str
    duration_seconds: float
    byte_range: str | None = None
    codec: str | None = None
    fingerprint_hint: str | None = None
    segment_metadata: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class ManifestPollResult(BaseModel):
    session_id: int
    manifest_type: str
    new_segments: int
    latest_sequence: int | None = None
    status: str


class RebroadcastScanCreate(BaseModel):
    event_id: int
    target_url: HttpUrl


class RebroadcastCandidateRead(BaseModel):
    id: int
    scan_id: int
    url: str
    title: str | None = None
    indicator: str
    confidence: float
    payload: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class RebroadcastScanRead(BaseModel):
    id: int
    event_id: int
    target_url: str
    status: str
    findings_summary: str | None = None
    scan_metadata: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
