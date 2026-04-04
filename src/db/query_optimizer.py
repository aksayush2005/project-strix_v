"""
Database query optimization and performance utilities

Implements efficient query building, indexing strategies, and caching.
"""

import logging
from typing import Optional, List, Any
from datetime import datetime, timedelta
from sqlalchemy import func, select, and_, or_
from sqlalchemy.orm import Session, joinedload

from src.models.asset import Asset
from src.models.incident import Incident, Evidence, EnforcementAction
from src.models.scan import ScanJob, ScanObservation

logger = logging.getLogger(__name__)


class QueryOptimizer:
    """Optimized database query builder."""
    
    @staticmethod
    def get_assets_optimized(
        db: Session,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        asset_type: Optional[str] = None,
    ) -> tuple[List[Asset], int]:
        """
        Fetch assets with optimized query.
        
        Uses eager loading and filtering to minimize N+1 queries.
        """
        query = db.query(Asset)
        
        # Add filters
        if search:
            query = query.filter(
                Asset.title.ilike(f"%{search}%")
                | Asset.rights_owner.ilike(f"%{search}%")
            )
        
        if asset_type:
            query = query.filter(Asset.asset_type == asset_type)
        
        # Count total (separate query for efficiency)
        total = query.count()
        
        # Apply pagination and fetch
        assets = query.order_by(Asset.created_at.desc()).offset(skip).limit(limit).all()
        
        logger.debug(f"Fetched {len(assets)} assets (total: {total})")
        return assets, total
    
    @staticmethod
    def get_incidents_optimized(
        db: Session,
        skip: int = 0,
        limit: int = 50,
        classification: Optional[str] = None,
        min_confidence: Optional[float] = None,
        max_confidence: Optional[float] = None,
        min_urgency: Optional[float] = None,
        platform: Optional[str] = None,
        sort_by: str = "-urgency",
    ) -> tuple[List[Incident], int]:
        """
        Fetch incidents with optimized query.
        
        Includes eager loading of relationships to avoid N+1 queries.
        """
        query = db.query(Incident)
        
        # Eager load relationships
        query = query.options(
            joinedload(Incident.evidence),
            joinedload(Incident.enforcement_actions),
            joinedload(Incident.scan_job)
        )
        
        # Add filters
        filters = []
        
        if classification:
            filters.append(Incident.classification == classification)
        
        if min_confidence is not None:
            filters.append(Incident.visual_similarity >= min_confidence)
        
        if max_confidence is not None:
            filters.append(Incident.visual_similarity <= max_confidence)
        
        if min_urgency is not None:
            filters.append(Incident.urgency_score >= min_urgency)
        
        if platform:
            # Join with evidence for platform filtering
            filters.append(Evidence.platform == platform)
            query = query.join(Evidence)
        
        if filters:
            query = query.filter(and_(*filters))
        
        # Count total
        total = query.count()
        
        # Apply sorting
        if sort_by == "-urgency":
            query = query.order_by(Incident.urgency_score.desc())
        elif sort_by == "urgency":
            query = query.order_by(Incident.urgency_score.asc())
        elif sort_by == "-confidence":
            query = query.order_by(Incident.visual_similarity.desc())
        elif sort_by == "confidence":
            query = query.order_by(Incident.visual_similarity.asc())
        elif sort_by == "-created_at":
            query = query.order_by(Incident.created_at.desc())
        else:
            query = query.order_by(Incident.created_at.desc())
        
        # Apply pagination
        incidents = query.offset(skip).limit(limit).all()
        
        logger.debug(f"Fetched {len(incidents)} incidents (total: {total})")
        return incidents, total
    
    @staticmethod
    def get_high_priority_incidents(
        db: Session,
        limit: int = 20,
    ) -> List[Incident]:
        """
        Fetch high-priority incidents for dashboard.
        
        Uses composite sorting (urgency, confidence, recency).
        """
        incidents = db.query(Incident).filter(
            Incident.classification.in_(["suspicious", "unauthorized"]),
            Incident.urgency_score >= 0.7,
            Incident.status == "open"
        ).order_by(
            Incident.urgency_score.desc(),
            Incident.visual_similarity.desc(),
            Incident.created_at.desc()
        ).limit(limit).all()
        
        return incidents
    
    @staticmethod
    def get_recent_scan_results(
        db: Session,
        asset_id: int,
        hours: int = 24,
        limit: int = 100,
    ) -> List[ScanObservation]:
        """
        Fetch recent scan observations for an asset.
        
        Filters by timestamp for efficiency.
        """
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        observations = db.query(ScanObservation).join(
            ScanJob
        ).filter(
            ScanJob.asset_id == asset_id,
            ScanObservation.created_at >= cutoff_time
        ).order_by(
            ScanObservation.created_at.desc()
        ).limit(limit).all()
        
        return observations
    
    @staticmethod
    def get_enforcement_stats(db: Session) -> dict:
        """
        Get enforcement action statistics.
        
        Efficient aggregation query.
        """
        stats = db.query(
            EnforcementAction.action_type,
            EnforcementAction.status,
            func.count(EnforcementAction.id).label("count")
        ).group_by(
            EnforcementAction.action_type,
            EnforcementAction.status
        ).all()
        
        result = {}
        for action_type, status, count in stats:
            if action_type not in result:
                result[action_type] = {}
            result[action_type][status] = count
        
        return result
    
    @staticmethod
    def get_platform_stats(db: Session) -> dict:
        """
        Get statistics by platform.
        
        Aggregation across observations and incidents.
        """
        stats = db.query(
            Evidence.platform,
            func.count(Evidence.id).label("total"),
            func.avg(Evidence.confidence).label("avg_confidence")
        ).group_by(
            Evidence.platform
        ).all()
        
        result = {}
        for platform, total, avg_conf in stats:
            result[platform] = {
                "total_findings": total,
                "avg_confidence": float(avg_conf) if avg_conf else 0.0
            }
        
        return result


class QueryCache:
    """Simple in-memory query result cache."""
    
    def __init__(self, ttl_seconds: int = 300):
        """Initialize cache with TTL."""
        self.cache = {}
        self.ttl_seconds = ttl_seconds
    
    def get(self, key: str) -> Optional[Any]:
        """Get cached value if not expired."""
        if key in self.cache:
            entry = self.cache[key]
            if datetime.utcnow() < entry["expires"]:
                logger.debug(f"Cache hit: {key}")
                return entry["value"]
            else:
                # Expired, remove
                del self.cache[key]
        
        return None
    
    def set(self, key: str, value: Any) -> None:
        """Cache a value with expiration."""
        self.cache[key] = {
            "value": value,
            "expires": datetime.utcnow() + timedelta(seconds=self.ttl_seconds)
        }
        logger.debug(f"Cache set: {key}")
    
    def invalidate(self, pattern: Optional[str] = None) -> None:
        """Invalidate cache entries."""
        if pattern is None:
            self.cache.clear()
            logger.debug("Cache cleared")
        else:
            # Clear entries matching pattern
            keys_to_delete = [k for k in self.cache.keys() if pattern in k]
            for key in keys_to_delete:
                del self.cache[key]
            logger.debug(f"Cache invalidated: {len(keys_to_delete)} entries")


# Global cache instance
query_cache = QueryCache(ttl_seconds=300)


class AnalyticsQuery:
    """Complex analytics queries with caching."""
    
    @staticmethod
    def get_dashboard_summary(db: Session) -> dict:
        """Get comprehensive dashboard summary."""
        cache_key = "dashboard_summary"
        
        # Try cache first
        cached = query_cache.get(cache_key)
        if cached:
            return cached
        
        # Build summary
        summary = {
            "total_assets": db.query(func.count(Asset.id)).scalar() or 0,
            "total_incidents": db.query(func.count(Incident.id)).scalar() or 0,
            "unauthorized_incidents": db.query(func.count(Incident.id)).filter(
                Incident.classification == "unauthorized"
            ).scalar() or 0,
            "suspicious_incidents": db.query(func.count(Incident.id)).filter(
                Incident.classification == "suspicious"
            ).scalar() or 0,
            "avg_incident_confidence": db.query(
                func.avg(Incident.visual_similarity)
            ).scalar() or 0.0,
            "platform_distribution": QueryOptimizer.get_platform_stats(db),
            "enforcement_stats": QueryOptimizer.get_enforcement_stats(db),
        }
        
        # Cache result
        query_cache.set(cache_key, summary)
        
        return summary
    
    @staticmethod
    def get_incident_trends(db: Session, days: int = 30) -> dict:
        """Get incident trends over time period."""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        # Group by date and classification
        trends = db.query(
            func.date(Incident.created_at).label("date"),
            Incident.classification,
            func.count(Incident.id).label("count")
        ).filter(
            Incident.created_at >= cutoff_date
        ).group_by(
            func.date(Incident.created_at),
            Incident.classification
        ).order_by(
            func.date(Incident.created_at)
        ).all()
        
        # Format result
        result = {}
        for date, classification, count in trends:
            date_str = str(date)
            if date_str not in result:
                result[date_str] = {}
            result[date_str][classification] = count
        
        return result


# Database index recommendations for production
DATABASE_INDICES = [
    # Asset indices
    ("asset", ["created_at"], "for recency queries"),
    ("asset", ["asset_type"], "for type filtering"),
    ("asset", ["rights_owner"], "for owner filtering"),
    
    # Incident indices
    ("incident", ["classification"], "for classification filtering"),
    ("incident", ["visual_similarity"], "for confidence filtering"),
    ("incident", ["urgency_score"], "for priority sorting"),
    ("incident", ["created_at"], "for recency queries"),
    ("incident", ["status"], "for status filtering"),
    
    # Evidence indices
    ("evidence", ["platform"], "for platform filtering"),
    ("evidence", ["confidence"], "for confidence queries"),
    ("evidence", ["incident_id"], "for incident lookups"),
    
    # ScanJob indices
    ("scan_job", ["asset_id"], "for asset scan lookups"),
    ("scan_job", ["status"], "for status filtering"),
    ("scan_job", ["created_at"], "for recency queries"),
    
    # EnforcementAction indices
    ("enforcement_action", ["incident_id"], "for incident lookups"),
    ("enforcement_action", ["status"], "for status tracking"),
    ("enforcement_action", ["created_at"], "for timeline queries"),
]
