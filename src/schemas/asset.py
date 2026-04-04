from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class AssetCreate(BaseModel):
    asset_key: str = Field(..., examples=["AG-IMG-001"])
    title: str
    rights_owner: str
    event: Optional[str] = Field(None, examples=["Champions League Final 2025"])
    source_uri: Optional[str] = Field(None, description="URL of the media asset (use when not uploading a file)")
    content_type: str = Field("image/jpeg", examples=["image/jpeg", "image/png", "video/mp4"])
    allowed_channels: list[str] = Field(
        default_factory=list,
        examples=[["official-website", "partner-press"]],
        description="Distribution channels where this asset is licensed",
    )
    watermark_profile: str = "premium-release"
    watermark_strength: float = 0.82
    metadata_json: dict = Field(default_factory=dict)
    notes: Optional[str] = None


class AssetRead(AssetCreate):
    id: int
    status: str
    fingerprint_vector: Optional[list[float]] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
