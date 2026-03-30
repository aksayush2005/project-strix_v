from sqlalchemy import JSON, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, TimestampMixin


class PolicySnapshot(TimestampMixin, Base):
    __tablename__ = "policy_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    exploration_rate: Mapped[float] = mapped_column(Float, default=0.1)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.72)
    watermark_strength: Mapped[float] = mapped_column(Float, default=0.82)
    reward_weights: Mapped[dict] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(default=True)
