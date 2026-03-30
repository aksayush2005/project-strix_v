from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.asset import AssetCreate, AssetRead
from src.services.asset_service import AssetService

router = APIRouter()


@router.post("/upload", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def upload_asset(payload: AssetCreate, db: Session = Depends(get_db)) -> AssetRead:
    return AssetService(db).create_asset(payload)


@router.get("", response_model=list[AssetRead])
def list_assets(db: Session = Depends(get_db)) -> list[AssetRead]:
    return AssetService(db).list_assets()


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, db: Session = Depends(get_db)) -> AssetRead:
    asset = AssetService(db).get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset
