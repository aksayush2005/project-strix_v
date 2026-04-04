"""
Continuous Monitoring Task

Monitors registered URLs for new uploads and piracy 24/7.
Runs as a background task to periodically scan known sources.
"""

import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from src.db.session import SessionLocal
from src.models.asset import Asset
from src.models.scan import ScanJob, ScanObservation
from src.models.policy import PolicySnapshot
from src.services.platforms.connectors import PlatformConnectorService
from src.services.ml.decisioning import DecisionService
from src.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


class URLMonitorRegistry:
    """Registry of URLs to continuously monitor for piracy."""
    
    def __init__(self):
        self.monitored_urls = {}  # asset_id -> (last_check, urls)
        self.check_interval = timedelta(hours=6)  # Check every 6 hours
    
    def add_url(self, asset_id: int, url: str):
        """Add a URL to the monitoring registry."""
        if asset_id not in self.monitored_urls:
            self.monitored_urls[asset_id] = (datetime.utcnow(), set())
        
        _, urls = self.monitored_urls[asset_id]
        urls.add(url)
        logger.info(f"[Monitor] Added URL for asset {asset_id}: {url}")
    
    def should_check(self, asset_id: int) -> bool:
        """Check if asset due for re-monitoring."""
        if asset_id not in self.monitored_urls:
            return False
        
        last_check, _ = self.monitored_urls[asset_id]
        return datetime.utcnow() - last_check >= self.check_interval
    
    def get_urls(self, asset_id: int) -> set:
        """Get URLs for an asset."""
        if asset_id not in self.monitored_urls:
            return set()
        
        _, urls = self.monitored_urls[asset_id]
        return urls


# Global registry instance
monitor_registry = URLMonitorRegistry()


@celery_app.task(name="monitor.continuous_crawl")
def continuous_crawl_task():
    """
    Continuous crawling task - runs periodically (e.g., every hour).
    Monitors registered URLs and checks for new violations.
    """
    db: Session = SessionLocal()
    try:
        logger.info("[ContinuousCrawl] Starting continuous monitoring cycle")
        
        # Get all active assets
        assets = db.query(Asset).all()
        policy = db.query(PolicySnapshot).filter(PolicySnapshot.is_active.is_(True)).first()
        
        if not policy:
            logger.warning("[ContinuousCrawl] No active policy found - skipping monitoring")
            return {"status": "no_policy"}
        
        checked_count = 0
        violations_found = 0
        
        for asset in assets:
            # Check if this asset is due for monitoring
            if not monitor_registry.should_check(asset.id):
                continue
            
            checked_count += 1
            
            try:
                # Perform monitoring
                observations = asyncio.run(
                    PlatformConnectorService().collect_observations(
                        asset, 
                        ["web", "youtube", "telegram", "discord"]  # Check all platforms
                    )
                )
                
                if observations:
                    # Create scan job for findings
                    scan = ScanJob(
                        asset_id=asset.id,
                        targets=["web", "youtube"],
                        priority="high" if len(observations) > 3 else "medium",
                        requested_by="continuous_monitor",
                        status="completed",
                        orchestration_state={
                            "phase": "monitoring",
                            "timestamp": datetime.utcnow().isoformat(),
                            "observation_count": len(observations),
                        },
                    )
                    db.add(scan)
                    db.flush()
                    
                    # Add observations and build ScanObservation objects for decision
                    scan_observations: list[ScanObservation] = []
                    for obs_data in observations:
                        observation = ScanObservation(
                            scan_job_id=scan.id,
                            **obs_data
                        )
                        db.add(observation)
                        scan_observations.append(observation)
                    
                    db.flush()
                    
                    # Check decision with actual ScanObservation objects
                    decision = DecisionService().build_decision(scan_observations, policy)
                    
                    if decision["confidence"] > policy.confidence_threshold:
                        violations_found += 1
                        logger.warning(
                            f"[ContinuousCrawl] Violation detected on {asset.title}: "
                            f"confidence={decision['confidence']:.2f}"
                        )
                    
                    db.commit()
                    logger.info(f"[ContinuousCrawl] Found {len(observations)} observations for {asset.title}")
            
            except Exception as exc:
                logger.error(f"[ContinuousCrawl] Error monitoring asset {asset.id}: {exc}")
                continue
        
        logger.info(
            f"[ContinuousCrawl] Cycle complete: checked {checked_count} assets, "
            f"found {violations_found} violations"
        )
        
        return {
            "status": "success",
            "assets_checked": checked_count,
            "violations_found": violations_found,
        }
    
    except Exception as exc:
        logger.error(f"[ContinuousCrawl] Task failed: {exc}")
        return {"status": "failed", "error": str(exc)}
    
    finally:
        db.close()


@celery_app.task(name="monitor.deep_crawl")
def deep_crawl_task(asset_id: int):
    """
    Deep crawl an asset - check for mirrors, reposts, and related content.
    More intensive than continuous crawl.
    """
    db: Session = SessionLocal()
    try:
        logger.info(f"[DeepCrawl] Starting deep crawl for asset {asset_id}")
        
        asset = db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            logger.warning(f"[DeepCrawl] Asset {asset_id} not found")
            return {"status": "not_found"}
        
        connector = PlatformConnectorService()
        
        # Perform comprehensive deep search
        observations = asyncio.run(connector._deep_web_search(asset, max_queries=10))
        
        logger.info(f"[DeepCrawl] Deep search found {len(observations)} potential matches")
        
        # Check direct piracy sites
        piracy_matches = asyncio.run(connector._check_direct_piracy_sites(asset))
        logger.info(f"[DeepCrawl] Direct site check found {len(piracy_matches)} matches")
        
        # Crawl each URL for mirrors
        mirror_count = 0
        for obs in observations:
            try:
                mirrors = asyncio.run(
                    connector._crawl_for_mirrors(obs["url"], max_depth=2)
                )
                mirror_count += len(mirrors)
                logger.debug(f"[DeepCrawl] Found {len(mirrors)} mirrors for {obs['url']}")
            except Exception as exc:
                logger.debug(f"[DeepCrawl] Mirror crawl failed: {exc}")
        
        logger.info(
            f"[DeepCrawl] Complete: {len(observations)} primary + {len(piracy_matches)} piracy + "
            f"{mirror_count} mirrors = {len(observations) + len(piracy_matches) + mirror_count} total"
        )
        
        return {
            "status": "success",
            "asset_id": asset_id,
            "primary_matches": len(observations),
            "piracy_matches": len(piracy_matches),
            "mirrors_found": mirror_count,
        }
    
    except Exception as exc:
        logger.error(f"[DeepCrawl] Task failed: {exc}")
        return {"status": "failed", "error": str(exc)}
    
    finally:
        db.close()


def register_url_for_monitoring(asset_id: int, url: str):
    """
    Register a URL to be continuously monitored for new violations.
    Called when a violation is detected.
    """
    monitor_registry.add_url(asset_id, url)
    logger.info(f"[Monitor] Registered {url} for asset {asset_id}")


import asyncio
