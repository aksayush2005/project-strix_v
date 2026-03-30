from sqlalchemy.orm import Session

from src.core.config import settings
from src.models.policy import PolicySnapshot


class PolicyService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create_active_policy(self) -> PolicySnapshot:
        policy = self.db.query(PolicySnapshot).filter(PolicySnapshot.is_active.is_(True)).first()
        if policy:
            return policy

        policy = PolicySnapshot(
            name=settings.default_policy_name,
            exploration_rate=0.1,
            confidence_threshold=0.72,
            watermark_strength=0.82,
            reward_weights={
                "detection_success": 1.0,
                "false_positive_penalty": -1.2,
                "suppression_speed": 0.8,
                "cost_efficiency": 0.5,
            },
            is_active=True,
        )
        self.db.add(policy)
        self.db.commit()
        self.db.refresh(policy)
        return policy
