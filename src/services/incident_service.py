"""
Incident Service - Response Layer Integration

Manages incident lifecycle:
- Detection and creation
- Analyst review and feedback
- Evidence organization
- Enforcement action queuing

Integrates all agents in the Response and Learning layers:
- Response Agent: Prepare alerts and organize evidence
- Learning Agent: Record analyst feedback for policy improvement
"""

import logging
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from src.models.incident import EnforcementAction, Incident, AnalystFeedback, Evidence
from src.schemas.incident import IncidentResponseAction, IncidentReview, AnalystFeedback as AnalystFeedbackSchema
from src.services.agents.orchestrator import ResponseOrchestrator, LearningAgent
from src.services.ml.decisioning import DecisionService

logger = logging.getLogger(__name__)


class IncidentService:
    """Service for managing incidents across review and enforcement workflows."""
    
    def __init__(self, db: Session) -> None:
        self.db = db
        self.response_orchestrator = ResponseOrchestrator()
        self.learning_agent = LearningAgent()
        self.decision_service = DecisionService()

    def list_incidents(self) -> list[Incident]:
        """List all incidents, ordered by most recent."""
        return (
            self.db.query(Incident)
            .options(
                selectinload(Incident.evidence_items),
                selectinload(Incident.asset),
            )
            .order_by(Incident.urgency_score.desc(), Incident.created_at.desc())
            .all()
        )

    def get_incident(self, incident_id: int) -> Incident | None:
        """Get incident with related evidence and feedback."""
        return (
            self.db.query(Incident)
            .options(
                selectinload(Incident.evidence_items),
                selectinload(Incident.feedback),
                selectinload(Incident.actions),
                selectinload(Incident.asset),
            )
            .filter(Incident.id == incident_id)
            .first()
        )

    def create_incident(self, asset_id: int, scan_job_id: int | None, 
                       summary: str, evidence_signals: dict) -> Incident:
        """
        Create a new incident from scan findings.
        
        Integrates Judge Agent decision logic via DecisionService.
        
        Args:
            asset_id: Protected asset
            scan_job_id: Associated scan job
            summary: Human-readable summary
            evidence_signals: Multimodal signals for risk scoring
            
        Returns:
            Created Incident with decision computed
        """
        # Use DecisionService (Judge Agent) to score evidence
        score_result = self.decision_service.score_evidence_multimodal(evidence_signals)
        
        # Create incident with all signal data
        incident = Incident(
            asset_id=asset_id,
            scan_job_id=scan_job_id,
            summary=summary,
            classification=score_result["classification"],
            visual_similarity=evidence_signals.get("visual_similarity", 0.0),
            ocr_overlap=evidence_signals.get("ocr_overlap", 0.0),
            watermark_score=evidence_signals.get("watermark_score", 0.0),
            source_trust=evidence_signals.get("source_trust", 0.0),
            propagation_speed=evidence_signals.get("propagation_speed", 0.0),
            policy_mismatch=evidence_signals.get("policy_mismatch", False),
            infringement_confidence=score_result["risk_score"],
            urgency_score=min(1.0, score_result["risk_score"] + (0.15 if evidence_signals.get("policy_mismatch") else 0.0)),
            attack_type=evidence_signals.get("attack_type", "unknown"),
            decision_payload=score_result,
        )
        
        self.db.add(incident)
        self.db.commit()
        self.db.refresh(incident)
        
        logger.info(
            "[IncidentService] Created incident %d: classification=%s confidence=%.2f urgency=%.2f",
            incident.id, incident.classification, incident.infringement_confidence, incident.urgency_score
        )
        
        return incident

    def review_incident(self, incident_id: int, review: IncidentReview) -> Incident | None:
        """
        README: POST /api/incidents/{id}/review
        
        Analyst reviews a finding and marks as authorized, suspicious, or unauthorized.
        Logs decision in decision_payload for Learning Agent feedback loop.
        
        Integrates:
        - Response Agent: Alert preparation
        - Learning Agent: Feedback recording
        """
        incident = self.get_incident(incident_id)
        if not incident:
            return None

        # Update incident with review
        incident.status = review.status
        incident.analyst_review = review.status
        incident.analyst_notes = review.reviewer_notes
        incident.reviewed_at = datetime.utcnow()
        
        # Append review decision to decision_payload for Learning Agent
        payload = dict(incident.decision_payload or {})
        payload["analyst_review"] = {
            "status": review.status,
            "reviewer_notes": review.reviewer_notes,
            "timestamp": datetime.utcnow().isoformat(),
            "confidence_adjustment": review.confidence_adjustment,
        }
        incident.decision_payload = payload

        self.db.commit()
        self.db.refresh(incident)
        
        # Record feedback in Learning Agent
        self.learning_agent.record_feedback(
            incident_id,
            review.status,
            review.confidence_adjustment,
            review.reviewer_notes
        )
        
        logger.info(
            "[IncidentService] Incident %d reviewed as '%s' with confidence adjustment %.2f",
            incident_id, review.status, review.confidence_adjustment
        )
        
        return incident

    def record_analyst_feedback(self, incident_id: int, 
                               feedback: AnalystFeedbackSchema) -> AnalystFeedback:
        """
        Record detailed analyst feedback for learning.
        
        Integrates Learning Agent to improve:
        - Risk scoring accuracy
        - Policy threshold tuning
        - Attack classification
        """
        incident = self.get_incident(incident_id)
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found"
            )
        
        # Create feedback record
        analyst_feedback = AnalystFeedback(
            incident_id=incident_id,
            decision=feedback.decision,
            confidence_adjustment=feedback.confidence_adjustment,
            analyst_notes=feedback.analyst_notes,
            revision_reason=feedback.revision_reason,
            outcome_observed=feedback.outcome_observed,
            reward_signal=feedback.reward_signal,
        )
        
        self.db.add(analyst_feedback)
        self.db.commit()
        self.db.refresh(analyst_feedback)
        
        # Feed to Learning Agent
        self.learning_agent.record_feedback(
            incident_id,
            feedback.decision,
            feedback.confidence_adjustment,
            feedback.analyst_notes,
        )
        
        logger.info(
            "[IncidentService] Recorded analyst feedback for incident %d: decision=%s reward=%.2f",
            incident_id, feedback.decision, feedback.reward_signal
        )
        
        return analyst_feedback

    def create_response_action(self, payload: IncidentResponseAction) -> EnforcementAction:
        """
        Queue enforcement action for an incident.
        
        Integrates Response Agent to:
        - Organize evidence package
        - Queue enforcement (takedown, DMCA, etc.)
        - Track action status
        """
        incident = self.get_incident(payload.incident_id)
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Incident does not exist"
            )

        # Use Response Agent to prepare action payload
        action_payload = self.response_orchestrator.prepare_action(
            incident, payload.action, payload.include_evidence
        )

        action = EnforcementAction(
            incident_id=payload.incident_id,
            action_type=payload.action,
            status="queued",
            response_payload=action_payload,
            notes=payload.notes,
        )
        
        self.db.add(action)
        self.db.commit()
        self.db.refresh(action)
        
        logger.info(
            "[IncidentService] Enforcement action queued: incident=%d action=%s",
            payload.incident_id, payload.action
        )
        
        return action

    def add_evidence(self, incident_id: int, evidence_type: str, location: str,
                    confidence: float, payload: dict) -> Evidence:
        """
        Add evidence item to incident.
        
        Evidence contributes to misuse risk score:
        - visual: Image/frame matching
        - ocr: Text extraction
        - watermark: Watermark recovery
        - timing: Propagation patterns
        - source: Source credibility
        """
        incident = self.get_incident(incident_id)
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found"
            )
        
        evidence = Evidence(
            incident_id=incident_id,
            evidence_type=evidence_type,
            location=location,
            confidence=confidence,
            payload=payload,
        )
        
        self.db.add(evidence)
        self.db.commit()
        self.db.refresh(evidence)
        
        logger.debug(
            "[IncidentService] Added evidence to incident %d: type=%s conf=%.2f",
            incident_id, evidence_type, confidence
        )
        
        return evidence

    def get_incidents_summary(self) -> dict:
        """
        Get summary statistics for incidents dashboard.
        
        Returns counts by classification, status, and metrics.
        """
        incidents = self.list_incidents()
        
        if not incidents:
            return {
                "total_incidents": 0,
                "by_classification": {},
                "by_status": {},
                "mean_urgency": 0.0,
                "mean_confidence": 0.0,
                "high_priority_count": 0,
            }
        
        # Count by classification
        by_class = {}
        for inc in incidents:
            cls = inc.classification
            by_class[cls] = by_class.get(cls, 0) + 1
        
        # Count by status
        by_status = {}
        for inc in incidents:
            st = inc.status
            by_status[st] = by_status.get(st, 0) + 1
        
        # Calculate metrics
        mean_urgency = sum(i.urgency_score for i in incidents) / len(incidents)
        mean_confidence = sum(i.infringement_confidence for i in incidents) / len(incidents)
        high_priority = sum(1 for i in incidents if i.urgency_score > 0.7)
        
        return {
            "total_incidents": len(incidents),
            "by_classification": by_class,
            "by_status": by_status,
            "mean_urgency": round(mean_urgency, 4),
            "mean_confidence": round(mean_confidence, 4),
            "high_priority_count": high_priority,
        }
