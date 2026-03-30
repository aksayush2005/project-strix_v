from sqlalchemy.orm import Session

from src.models.asset import Asset
from src.schemas.asset import AssetCreate
from src.services.ml.fingerprinting import FingerprintService
from src.services.ml.watermarking import WatermarkService


class AssetService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_asset(self, payload: AssetCreate) -> Asset:
        fingerprint_vector = FingerprintService().generate_asset_fingerprint(payload.asset_key, payload.title)
        watermark_strength = WatermarkService().recommend_strength(payload.watermark_strength, payload.content_type)
        asset = Asset(
            asset_key=payload.asset_key,
            title=payload.title,
            rights_owner=payload.rights_owner,
            source_uri=payload.source_uri,
            content_type=payload.content_type,
            watermark_profile=payload.watermark_profile,
            watermark_strength=watermark_strength,
            metadata_json=payload.metadata_json,
            notes=payload.notes,
            fingerprint_vector=fingerprint_vector,
        )
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def list_assets(self) -> list[Asset]:
        return self.db.query(Asset).order_by(Asset.created_at.desc()).all()

    def get_asset(self, asset_id: int) -> Asset | None:
        return self.db.query(Asset).filter(Asset.id == asset_id).first()
