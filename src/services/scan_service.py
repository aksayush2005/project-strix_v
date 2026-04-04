"""
Scan Service & Cross-Platform Monitoring

Implements AegisGuard++ Monitoring Layer (Section 6.3) which:
1. Scans configured public sources for candidate media
2. Discovered media from websites, social posts, open channels
3. Normalizes content for comparison against protected assets
4. Supports extensible platform connectors

Monitoring constraints (README Section 9):
- No access to private encrypted chats without authorization
- Platform APIs may limit visibility/rate
- Enforcement depends on platform cooperation
"""

import logging
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload
from datetime import datetime

from src.models.asset import Asset
from src.models.scan import ScanJob, ScanObservation
from src.schemas.scan import ScanJobCreate
from src.tasks.pipeline import run_scan_pipeline_task

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Platform Configuration (connectors are now handled by PlatformConnectorService)
# ──────────────────────────────────────────────────────────────────────────────

SUPPORTED_PLATFORMS = {
    "youtube": {
        "name": "YouTube",
        "content_types": ["video/mp4"],
        "description": "YouTube video search and analysis"
    },
    "web": {
        "name": "Web Search",
        "content_types": ["image/jpeg", "image/png", "video/mp4"],
        "description": "General web search and website analysis"
    },
    "telegram": {
        "name": "Telegram",
        "content_types": ["image/jpeg", "image/png", "video/mp4", "audio/mpeg"],
        "description": "Telegram channel monitoring (requires bot token)"
    },
    "discord": {
        "name": "Discord",
        "content_types": ["image/jpeg", "image/png", "video/mp4", "audio/mpeg"],
        "description": "Discord server monitoring (requires bot token)"
    },
}


# ──────────────────────────────────────────────────────────────────────────────
# ScanService: Orchestrates multi-platform monitoring
# ──────────────────────────────────────────────────────────────────────────────

class ScanService:
    """
    Scan Service: Orchestrates cross-platform media monitoring.
    
    Coordinates with PlatformConnectorService for discovering candidate media
    across the internet while respecting access constraints.
    """
    
    def __init__(self, db: Session) -> None:
        self.db = db
        logger.info("[ScanService] Initialized - using PlatformConnectorService for platform detection")

    def create_scan(self, payload: ScanJobCreate) -> ScanJob:
        """
        Create and execute a scan job.
        
        Discovers candidate media across configured public sources
        and creates ScanObservation records with evidence.
        """
        # Verify asset exists
        asset = self.db.query(Asset).filter(Asset.id == payload.asset_id).first()
        if not asset:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset does not exist")

        logger.info("[ScanService] Creating scan for asset %d with targets: %s", 
                   payload.asset_id, payload.targets)

        # Create scan job record
        scan = ScanJob(
            asset_id=payload.asset_id,
            targets=payload.targets,
            priority=payload.priority,
            requested_by=payload.requested_by,
            status="queued",
            orchestration_state={
                "phase": "queued",
                "targets": payload.targets,
                "timestamp": datetime.utcnow().isoformat(),
            },
        )
        self.db.add(scan)
        self.db.commit()
        self.db.refresh(scan)

        # Trigger the scan pipeline task
        try:
            run_scan_pipeline_task(scan.id)
        except Exception as e:
            # Mark scan as failed if pipeline fails
            logger.error("[ScanService] Scan pipeline failed: %s", str(e))
            scan.status = "failed"
            scan.orchestration_state = {
                "phase": "failed",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }
            self.db.commit()

        return scan

    def execute_multi_platform_scan(self, asset: Asset, targets: list[str]) -> list[ScanObservation]:
        """
        Note: Multi-platform scanning is now handled by the scan pipeline
        which uses PlatformConnectorService for actual observation collection.
        
        This method is deprecated - observations are populated by the pipeline task
        in src/tasks/pipeline.py using PlatformConnectorService.
        """
        logger.warning("[ScanService] execute_multi_platform_scan is deprecated - use pipeline task instead")
        return []

    def list_scans(self) -> list[ScanJob]:
        """List all scan jobs."""
        return self.db.query(ScanJob).order_by(ScanJob.created_at.desc()).all()

    def get_scan(self, scan_id: int) -> ScanJob | None:
        """Get scan job with observations loaded."""
        return (
            self.db.query(ScanJob)
            .options(selectinload(ScanJob.observations))
            .filter(ScanJob.id == scan_id)
            .first()
        )

    def list_observations(self, scan_id: int) -> list[ScanObservation]:
        """List observations for a scan, ordered by similarity."""
        return (
            self.db.query(ScanObservation)
            .filter(ScanObservation.scan_job_id == scan_id)
            .order_by(ScanObservation.similarity_score.desc())
            .all()
        )

    def get_available_platforms(self) -> list[dict]:
        """Get list of available monitoring platforms."""
        return [
            {
                "key": key,
                "name": config["name"],
                "supported_content_types": config["content_types"],
                "description": config["description"]
            }
            for key, config in SUPPORTED_PLATFORMS.items()
        ]
