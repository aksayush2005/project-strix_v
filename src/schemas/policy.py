from datetime import datetime

from pydantic import BaseModel


class PolicySnapshotRead(BaseModel):
    id: int
    name: str
    exploration_rate: float
    confidence_threshold: float
    watermark_strength: float
    reward_weights: dict
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
