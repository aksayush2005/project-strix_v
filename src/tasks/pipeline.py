import asyncio

from sqlalchemy.orm import Session

from src.db.session import SessionLocal
from src.models.asset import Asset
from src.models.incident import Evidence, Incident
from src.models.policy import PolicySnapshot
from src.models.scan import ScanJob, ScanObservation
from src.services.ml.decisioning import DecisionService
from src.services.ml.learning import LearningService
from src.services.platforms.connectors import PlatformConnectorService
from src.tasks.celery_app import celery_app


@celery_app.task(name="scan.pipeline.run")
def run_scan_pipeline_task(scan_job_id: int) -> dict:
    db: Session = SessionLocal()
    try:
        scan = db.query(ScanJob).filter(ScanJob.id == scan_job_id).first()
        if not scan:
            return {"status": "missing", "scan_job_id": scan_job_id}

        asset = db.query(Asset).filter(Asset.id == scan.asset_id).first()
        policy = db.query(PolicySnapshot).filter(PolicySnapshot.is_active.is_(True)).first()
        if not asset or not policy:
            return {"status": "missing-dependencies", "scan_job_id": scan_job_id}

        scan.status = "running"
        scan.orchestration_state = {"phase": "scouting", "targets": scan.targets}
        db.commit()

        try:
            raw_observations = asyncio.run(PlatformConnectorService().collect_observations(asset, scan.targets))
        except PermissionError as exc:
            scan.status = "failed"
            scan.orchestration_state = {"phase": "failed", "reason": str(exc)}
            db.commit()
            return {"status": "failed", "scan_job_id": scan.id, "reason": str(exc)}
        observations: list[ScanObservation] = []
        for raw in raw_observations:
            observation = ScanObservation(scan_job_id=scan.id, **raw)
            db.add(observation)
            observations.append(observation)
        db.commit()

        for observation in observations:
            db.refresh(observation)

        decision = DecisionService().build_decision(observations, policy)
        incident = Incident(
            asset_id=asset.id,
            scan_job_id=scan.id,
            infringement_confidence=decision["confidence"],
            urgency_score=decision["urgency"],
            attack_type=decision["attack_type"],
            attribution_hypothesis=decision["attribution"],
            summary=decision["summary"],
            decision_payload={
                **decision,
                "learning_snapshot": LearningService().update_reward_snapshot(
                    policy, decision["confidence"], decision["urgency"]
                ),
            },
        )
        db.add(incident)
        db.commit()
        db.refresh(incident)

        for observation in observations:
            db.add(
                Evidence(
                    incident_id=incident.id,
                    evidence_type="multimodal-observation",
                    location=observation.source_reference,
                    confidence=observation.similarity_score,
                    payload=observation.evidence_payload,
                )
            )

        scan.status = "completed"
        scan.orchestration_state = {"phase": "completed", "incident_id": incident.id}
        db.commit()
        return {"status": "completed", "scan_job_id": scan.id, "incident_id": incident.id}
    finally:
        db.close()
