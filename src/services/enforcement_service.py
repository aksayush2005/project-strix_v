from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.models.incident import EnforcementAction
from src.schemas.incident import ResponseActionRead


class EnforcementService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_actions(self) -> list[EnforcementAction]:
        return self.db.query(EnforcementAction).order_by(EnforcementAction.created_at.desc()).all()

    def get_action(self, action_id: int) -> EnforcementAction:
        action = self.db.query(EnforcementAction).filter(EnforcementAction.id == action_id).first()
        if not action:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enforcement action not found")
        return action

    def create_action(self, incident_id: int, action_type: str, response_payload: dict, notes: str | None = None) -> EnforcementAction:
        action = EnforcementAction(
            incident_id=incident_id,
            action_type=action_type,
            status="queued",
            response_payload=response_payload,
            notes=notes,
        )
        self.db.add(action)
        self.db.commit()
        self.db.refresh(action)
        return action
