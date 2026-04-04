"""
Incidents API Routes

Endpoints for the Response Layer:
- List and retrieve incidents
- Review incidents (analyst feedback)
- Manage enforcement actions
- Access evidence packages
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.incident import (
    AnalystFeedback,
    AnalystFeedbackRead,
    EvidenceRead,
    IncidentRead,
    IncidentResponseAction,
    IncidentReview,
    ResponseActionRead,
)
from src.services.incident_service import IncidentService
from src.services.ml.learning import LearningService

router = APIRouter()


@router.get(
    "",
    response_model=list[IncidentRead],
    summary="List all detected media incidents",
    description="Retrieve all incidents with optional filtering by status or classification.",
)
def list_incidents(
    status_filter: str | None = Query(None, alias="status"),
    classification_filter: str | None = Query(None, alias="classification"),
    min_urgency: float | None = Query(None, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
) -> list[IncidentRead]:
    """
    List all detected incidents.
    
    Filters:
    - status: open, closed, archived
    - classification: authorized, suspicious, unauthorized
    - min_urgency: minimum urgency score (0.0-1.0)
    """
    incidents = IncidentService(db).list_incidents()
    
    # Apply filters
    if status_filter:
        incidents = [i for i in incidents if i.status == status_filter]
    if classification_filter:
        incidents = [i for i in incidents if i.classification == classification_filter]
    if min_urgency is not None:
        incidents = [i for i in incidents if i.urgency_score >= min_urgency]
    
    # Sort by urgency descending
    incidents.sort(key=lambda i: i.urgency_score, reverse=True)
    
    return incidents


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(incident_id: int, db: Session = Depends(get_db)) -> IncidentRead:
    """Retrieve a specific incident with all evidence and decision details."""
    incident = IncidentService(db).get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return incident


@router.get(
    "/{incident_id}/evidence",
    response_model=list[EvidenceRead],
    summary="Get evidence items for an incident",
)
def get_incident_evidence(incident_id: int, db: Session = Depends(get_db)) -> list[EvidenceRead]:
    """Retrieve all evidence items supporting an incident."""
    incident = IncidentService(db).get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return incident.evidence_items


@router.post(
    "/{incident_id}/review",
    response_model=IncidentRead,
    summary="Review an incident — mark as authorized, suspicious, or unauthorized",
    description=(
        "README canonical endpoint: POST /api/incidents/{id}/review. "
        "Updates incident status based on analyst review and logs the decision "
        "for the Learning Agent feedbackloop."
    ),
)
def review_incident(
    incident_id: int,
    review: IncidentReview,
    db: Session = Depends(get_db),
) -> IncidentRead:
    """
    Review finding: mark as authorized, suspicious, or unauthorized.
    
    Analyst decision feeds back to Learning Agent for policy improvement.
    """
    incident = IncidentService(db).review_incident(incident_id, review)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    
    # Record feedback in Learning Agent
    learning_service = LearningService()
    learning_service.update_reward_snapshot(
        policy=None,  # Will use default
        confidence=incident.infringement_confidence,
        urgency=incident.urgency_score,
        analyst_decision=review.status,
    )
    
    return incident


@router.post(
    "/{incident_id}/feedback",
    response_model=AnalystFeedbackRead,
    status_code=status.HTTP_201_CREATED,
    summary="Record analyst feedback for learning",
)
def record_feedback(
    incident_id: int,
    feedback: AnalystFeedback,
    db: Session = Depends(get_db),
) -> AnalystFeedbackRead:
    """
    Record detailed analyst feedback.
    
    Feeds into Learning Agent for:
    - Policy threshold tuning
    - Risk scoring improvement
    - Attack classification refinement
    """
    return IncidentService(db).record_analyst_feedback(incident_id, feedback)


@router.post(
    "/respond",
    response_model=ResponseActionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Queue enforcement action for incident",
)
def respond_to_incident(
    payload: IncidentResponseAction,
    db: Session = Depends(get_db),
) -> ResponseActionRead:
    """
    Queue an enforcement action (takedown, DMCA notice, platform report, etc.).
    
    Creates an entry in the enforcement workflow for Response Agent handling.
    """
    return IncidentService(db).create_response_action(payload)


@router.get(
    "/{incident_id}/actions",
    response_model=list[ResponseActionRead],
    summary="Get enforcement actions for incident",
)
def get_incident_actions(incident_id: int, db: Session = Depends(get_db)) -> list[ResponseActionRead]:
    """Retrieve all enforcement actions queued for an incident."""
    incident = IncidentService(db).get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return incident.actions


@router.get(
    "",
    response_model=dict,
    summary="Get incidents summary statistics",
    tags=["analytics"],
)
def incidents_summary(db: Session = Depends(get_db)) -> dict:
    """Get summary statistics for incidents dashboard."""
    return IncidentService(db).get_incidents_summary()
