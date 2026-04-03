from sqlalchemy.orm import Session
from typing import Dict, Any

from src.models.asset import Asset
from src.models.scan import ScanJob
from src.models.incident import Incident


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_system_stats(self) -> Dict[str, Any]:
        total_assets = self.db.query(Asset).count()
        total_scans = self.db.query(ScanJob).count()
        total_incidents = self.db.query(Incident).count()

        scan_status_counts = {}
        for status in ['queued', 'running', 'completed', 'failed']:
            scan_status_counts[status] = self.db.query(ScanJob).filter(ScanJob.status == status).count()

        incident_platforms = {}
        incidents = self.db.query(Incident).all()
        for inc in incidents:
            platform = getattr(inc, 'platform', 'unknown')
            incident_platforms[platform] = incident_platforms.get(platform, 0) + 1

        return {
            'total_assets': total_assets,
            'total_scans': total_scans,
            'total_incidents': total_incidents,
            'scan_status_counts': scan_status_counts,
            'incident_platforms': incident_platforms,
        }