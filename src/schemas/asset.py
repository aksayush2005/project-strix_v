from datetime import datetime

from pydantic import BaseModel, Field


class AssetCreate(BaseModel):
    asset_key: str = Field(..., examples=["AG-MOV-001"])
    title: str
    rights_owner: str
    source_uri: str
    content_type: str = "video/mp4"
    watermark_profile: str = "premium-release"
    watermark_strength: float = 0.82
    metadata_json: dict = Field(default_factory=dict)
    notes: str | None = None


class AssetRead(AssetCreate):
    id: int
    status: str
    fingerprint_vector: list[float] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
