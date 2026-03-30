from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.incident import IncidentRead, IncidentResponseAction, ResponseActionRead
from src.services.incident_service import IncidentService

router = APIRouter()


@router.get("", response_model=list[IncidentRead])
def list_incidents(db: Session = Depends(get_db)) -> list[IncidentRead]:
    return IncidentService(db).list_incidents()


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(incident_id: int, db: Session = Depends(get_db)) -> IncidentRead:
    incident = IncidentService(db).get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return incident


@router.post("/respond", response_model=ResponseActionRead, status_code=status.HTTP_201_CREATED)
def respond_to_incident(payload: IncidentResponseAction, db: Session = Depends(get_db)) -> ResponseActionRead:
    return IncidentService(db).create_response_action(payload)
