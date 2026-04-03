from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from src.models.incident import EnforcementAction, Incident
from src.schemas.incident import IncidentResponseAction
from src.services.agents.orchestrator import ResponseOrchestrator


class IncidentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_incidents(self) -> list[Incident]:
        return (
            self.db.query(Incident)
            .options(
                selectinload(Incident.evidence_items),
                selectinload(Incident.asset)
            )
            .order_by(Incident.created_at.desc())
            .all()
        )

    def get_incident(self, incident_id: int) -> Incident | None:
        return self.db.query(Incident).filter(Incident.id == incident_id).first()

    def create_response_action(self, payload: IncidentResponseAction) -> EnforcementAction:
        incident = self.get_incident(payload.incident_id)
        if not incident:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident does not exist")

        action = EnforcementAction(
            incident_id=payload.incident_id,
            action_type=payload.action,
            status="queued",
            response_payload=ResponseOrchestrator().prepare_action(incident, payload.action, payload.include_evidence),
            notes=payload.notes,
        )
        self.db.add(action)
        self.db.commit()
        self.db.refresh(action)
        return action
