from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.models.asset import Asset
from src.models.scan import ScanJob, ScanObservation
from src.schemas.scan import ScanJobCreate
from src.tasks.pipeline import run_scan_pipeline_task


class ScanService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_scan(self, payload: ScanJobCreate) -> ScanJob:
        asset = self.db.query(Asset).filter(Asset.id == payload.asset_id).first()
        if not asset:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset does not exist")

        scan = ScanJob(
            asset_id=payload.asset_id,
            targets=payload.targets,
            priority=payload.priority,
            requested_by=payload.requested_by,
            status="queued",
            orchestration_state={"phase": "queued", "targets": payload.targets},
        )
        self.db.add(scan)
        self.db.commit()
        self.db.refresh(scan)

        # Trigger the scan pipeline task synchronously for now
        try:
            run_scan_pipeline_task(scan.id)
        except Exception as e:
            # If task fails, mark as failed
            scan.status = "failed"
            scan.orchestration_state = {"phase": "failed", "error": str(e)}
            self.db.commit()

        return scan

    def list_scans(self) -> list[ScanJob]:
        return self.db.query(ScanJob).order_by(ScanJob.created_at.desc()).all()

    def get_scan(self, scan_id: int) -> ScanJob | None:
        return self.db.query(ScanJob).filter(ScanJob.id == scan_id).first()

    def list_observations(self, scan_id: int) -> list[ScanObservation]:
        return (
            self.db.query(ScanObservation)
            .filter(ScanObservation.scan_job_id == scan_id)
            .order_by(ScanObservation.created_at.desc())
            .all()
        )
