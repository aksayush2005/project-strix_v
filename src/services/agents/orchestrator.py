from src.models.incident import Incident


class ResponseOrchestrator:
    def prepare_action(self, incident: Incident, action: str, include_evidence: bool) -> dict:
        payload = {
            "recommended_action": action,
            "incident_status": incident.status,
            "urgency_score": incident.urgency_score,
            "attribution_hypothesis": incident.attribution_hypothesis,
        }
        if include_evidence:
            payload["evidence_count"] = len(incident.evidence_items)
            payload["confidence"] = incident.infringement_confidence
        return payload
