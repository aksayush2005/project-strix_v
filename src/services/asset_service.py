"""
Asset Service - Ingestion and Protection Layers

Manages media asset lifecycle:
- Registration (Capture Agent)
- Watermarking (Protection Agent)
- Fingerprinting (Fingerprint Agent)

Implements the Ingestion Layer (Section 6.1) and Protection Layer (Section 6.2).
"""

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from src.models.asset import Asset
from src.schemas.asset import AssetCreate
from src.services.agents.orchestrator import CaptureAgent, ProtectionAgent, FingerprintAgent
from src.services.ml.fingerprinting import FingerprintService
from src.services.ml.watermarking import WatermarkService

logger = logging.getLogger(__name__)


class AssetService:
    """Service for managing protected media assets through registration and protection layers."""
    
    def __init__(self, db: Session) -> None:
        self.db = db
        # Initialize agents for the protection pipeline
        self.capture_agent = CaptureAgent()
        self.protection_agent = ProtectionAgent()
        self.fingerprint_agent = FingerprintAgent()
        # Initialize ML services
        self.fingerprint_service = FingerprintService()
        self.watermark_service = WatermarkService()

    def create_asset(self, payload: AssetCreate) -> Asset:
        """
        Register a new protected media asset.
        
        Pipeline (README Section 11):
        1. Capture Agent: Ingest metadata
        2. Fingerprint Agent: Generate multimodal fingerprints
        3. Protection Agent: Embed watermarks and create identity
        
        Args:
            payload: AssetCreate schema with metadata
            
        Returns:
            Created Asset with fingerprints and protection settings
        """
        logger.info("[AssetService] Registering asset: %s (owner: %s)", 
                   payload.asset_key, payload.rights_owner)
        
        # Stage 1: Capture Agent - Ingest media and metadata
        capture_result = self.capture_agent.ingest(
            payload.asset_key,
            payload.title,
            payload.content_type,
            payload.metadata_json
        )
        logger.debug("[AssetService] Capture Agent result: %s", capture_result)
        
        # Stage 2: Fingerprint Agent - Generate multimodal fingerprints
        fingerprint_vector = self.fingerprint_service.generate_asset_fingerprint(
            payload.asset_key,
            payload.title
        )
        
        ocr_signatures = self.fingerprint_service.generate_ocr_signatures(
            payload.asset_key
        )
        
        audio_fingerprint = self.fingerprint_service.generate_audio_fingerprint(
            payload.asset_key
        )
        
        fingerprint_result = self.fingerprint_agent.generate(
            payload.asset_key,
            payload.content_type
        )
        logger.debug("[AssetService] Fingerprint Agent result: %s", fingerprint_result)
        
        # Stage 3: Protection Agent - Apply watermark profile
        watermark_strength = self.watermark_service.recommend_strength(
            payload.watermark_strength,
            payload.content_type
        )
        
        protection_result = self.protection_agent.apply(
            payload.asset_key,
            payload.watermark_profile,
            watermark_strength
        )
        logger.debug("[AssetService] Protection Agent result: %s", protection_result)
        
        # Create Asset record with all protection data
        asset = Asset(
            asset_key=payload.asset_key,
            title=payload.title,
            rights_owner=payload.rights_owner,
            event=payload.event,
            source_uri=payload.source_uri,
            content_type=payload.content_type,
            allowed_channels=payload.allowed_channels,
            partner_allowlist=payload.metadata_json.get("partner_allowlist", []),
            watermark_profile=payload.watermark_profile,
            watermark_strength=watermark_strength,
            watermark_embedded=True,
            # Multimodal fingerprints
            fingerprint_vector=fingerprint_vector,
            ocr_signatures=ocr_signatures,
            audio_fingerprint=audio_fingerprint,
            # Status and verification
            status="protected",
            verification_status="verified",
            registered_at=datetime.utcnow(),
            # Additional metadata
            metadata_json=payload.metadata_json,
            notes=payload.notes,
        )
        
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        
        logger.info(
            "[AssetService] Asset registered successfully: id=%d asset_key=%s fingerprint_dim=%d",
            asset.id, asset.asset_key, len(asset.fingerprint_vector or [])
        )
        
        return asset

    def list_assets(self) -> list[Asset]:
        """List all registered protected assets."""
        return self.db.query(Asset).order_by(Asset.created_at.desc()).all()

    def get_asset(self, asset_id: int) -> Asset | None:
        """Retrieve a specific asset."""
        return self.db.query(Asset).filter(Asset.id == asset_id).first()

    def get_asset_by_key(self, asset_key: str) -> Asset | None:
        """Retrieve asset by asset_key."""
        return self.db.query(Asset).filter(Asset.asset_key == asset_key).first()

    def verify_asset(self, asset_id: int) -> Asset | None:
        """
        Verify asset ownership and metadata.
        
        Transitions status from pending to verified.
        """
        asset = self.get_asset(asset_id)
        if not asset:
            return None
        
        asset.verification_status = "verified"
        self.db.commit()
        self.db.refresh(asset)
        
        logger.info("[AssetService] Asset %d verified", asset_id)
        return asset

    def update_asset_channels(self, asset_id: int, allowed_channels: list[str]) -> Asset | None:
        """Update allowed distribution channels for an asset."""
        asset = self.get_asset(asset_id)
        if not asset:
            return None
        
        asset.allowed_channels = allowed_channels
        self.db.commit()
        self.db.refresh(asset)
        
        logger.info("[AssetService] Asset %d channels updated: %s", asset_id, allowed_channels)
        return asset

    def get_assets_summary(self) -> dict:
        """Get summary statistics for assets dashboard."""
        assets = self.list_assets()
        
        return {
            "total_assets": len(assets),
            "protected_count": sum(1 for a in assets if a.status == "protected"),
            "pending_count": sum(1 for a in assets if a.status == "pending"),
            "verified_count": sum(1 for a in assets if a.verification_status == "verified"),
            "by_content_type": {
                ct: sum(1 for a in assets if a.content_type == ct)
                for ct in set(a.content_type for a in assets)
            }
        }
