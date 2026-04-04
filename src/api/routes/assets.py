import json
import os
import shutil
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.asset import AssetCreate, AssetRead
from src.services.asset_service import AssetService

router = APIRouter()

UPLOAD_DIR = "data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# Explicit OPTIONS handler for CORS preflight
@router.options("/upload-file", include_in_schema=False)
async def options_upload_file():
    """Handle CORS preflight requests."""
    return {"message": "OK"}


@router.post(
    "",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new protected media asset",
    description=(
        "Accepts either a JSON body (with source_uri) or "
        "multipart/form-data (with an uploaded file). "
        "Registers the asset, generates its fingerprint, and applies watermark settings."
    ),
)
async def register_asset(
    # ── JSON path ──────────────────────────────────────────────
    payload: AssetCreate | None = None,
    # ── Multipart / form-data path ─────────────────────────────
    asset_key: str | None = Form(None),
    title: str | None = Form(None),
    rights_owner: str | None = Form(None),
    event: str | None = Form(None),
    source_uri: str | None = Form(None),
    content_type: str = Form("image/jpeg"),
    allowed_channels: str = Form("[]"),       # JSON-encoded list
    watermark_profile: str = Form("premium-release"),
    watermark_strength: float = Form(0.82),
    metadata_json: str = Form("{}"),
    notes: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> AssetRead:
    # ── Determine which path was taken ─────────────────────────
    if payload is not None:
        # Pure JSON body
        create_payload = payload
    elif asset_key and title and rights_owner:
        # Form / multipart body
        saved_uri = source_uri

        if file is not None:
            ext = os.path.splitext(file.filename or "")[1] or ".bin"
            filename = f"{uuid.uuid4().hex}{ext}"
            dest = os.path.join(UPLOAD_DIR, filename)
            with open(dest, "wb") as f_out:
                shutil.copyfileobj(file.file, f_out)
            saved_uri = f"/static/{UPLOAD_DIR}/{filename}"

        try:
            channels = json.loads(allowed_channels)
        except (json.JSONDecodeError, ValueError):
            channels = [c.strip() for c in allowed_channels.split(",") if c.strip()]

        try:
            meta = json.loads(metadata_json)
        except (json.JSONDecodeError, ValueError):
            meta = {}

        create_payload = AssetCreate(
            asset_key=asset_key,
            title=title,
            rights_owner=rights_owner,
            event=event,
            source_uri=saved_uri,
            content_type=content_type,
            allowed_channels=channels,
            watermark_profile=watermark_profile,
            watermark_strength=watermark_strength,
            metadata_json=meta,
            notes=notes,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either a JSON body or form fields (asset_key, title, rights_owner).",
        )

    return AssetService(db).create_asset(create_payload)


# File upload endpoint - multipart/form-data only
@router.post(
    "/upload-file",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload media file directly",
)
async def upload_media_file(
    asset_key: str = Form(...),
    title: str = Form(...),
    rights_owner: str = Form(...),
    event: str | None = Form(None),
    content_type: str = Form("image/jpeg"),
    allowed_channels: str = Form("[]"),
    watermark_profile: str = Form("premium-release"),
    watermark_strength: float = Form(0.82),
    metadata_json: str = Form("{}"),
    notes: str | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> AssetRead:
    """Upload a media file (video, audio, or image)."""
    ext = os.path.splitext(file.filename or "")[1] or ".bin"
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(UPLOAD_DIR, filename)
    
    with open(dest, "wb") as f_out:
        shutil.copyfileobj(file.file, f_out)
    
    saved_uri = f"/static/{UPLOAD_DIR}/{filename}"
    
    try:
        channels = json.loads(allowed_channels)
    except (json.JSONDecodeError, ValueError):
        channels = [c.strip() for c in allowed_channels.split(",") if c.strip()]
    
    try:
        meta = json.loads(metadata_json)
    except (json.JSONDecodeError, ValueError):
        meta = {}
    
    # Auto-detect content type if set to default
    if content_type == "image/jpeg" and file.content_type:
        content_type = file.content_type
    
    create_payload = AssetCreate(
        asset_key=asset_key,
        title=title,
        rights_owner=rights_owner,
        event=event,
        source_uri=saved_uri,
        content_type=content_type,
        allowed_channels=channels,
        watermark_profile=watermark_profile,
        watermark_strength=watermark_strength,
        metadata_json=meta,
        notes=notes,
    )
    
    return AssetService(db).create_asset(create_payload)


# Alias kept for backward compatibility - handles both JSON and multipart/form-data
@router.post(
    "/upload",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def upload_asset_alias(
    # ── JSON path ──────────────────────────────────────────────
    payload: AssetCreate | None = None,
    # ── Multipart / form-data path ─────────────────────────────
    asset_key: str | None = Form(None),
    title: str | None = Form(None),
    rights_owner: str | None = Form(None),
    event: str | None = Form(None),
    source_uri: str | None = Form(None),
    content_type: str = Form("image/jpeg"),
    allowed_channels: str = Form("[]"),
    watermark_profile: str = Form("premium-release"),
    watermark_strength: float = Form(0.82),
    metadata_json: str = Form("{}"),
    notes: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> AssetRead:
    # Reuse the same logic as register_asset
    if payload is not None:
        create_payload = payload
    elif asset_key and title and rights_owner:
        saved_uri = source_uri
        
        if file is not None:
            ext = os.path.splitext(file.filename or "")[1] or ".bin"
            filename = f"{uuid.uuid4().hex}{ext}"
            dest = os.path.join(UPLOAD_DIR, filename)
            with open(dest, "wb") as f_out:
                shutil.copyfileobj(file.file, f_out)
            saved_uri = f"/static/{UPLOAD_DIR}/{filename}"
        
        try:
            channels = json.loads(allowed_channels)
        except (json.JSONDecodeError, ValueError):
            channels = [c.strip() for c in allowed_channels.split(",") if c.strip()]
        
        try:
            meta = json.loads(metadata_json)
        except (json.JSONDecodeError, ValueError):
            meta = {}
        
        create_payload = AssetCreate(
            asset_key=asset_key,
            title=title,
            rights_owner=rights_owner,
            event=event,
            source_uri=saved_uri,
            content_type=content_type,
            allowed_channels=channels,
            watermark_profile=watermark_profile,
            watermark_strength=watermark_strength,
            metadata_json=meta,
            notes=notes,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either a JSON body or form fields (asset_key, title, rights_owner).",
        )
    
    return AssetService(db).create_asset(create_payload)


@router.get("", response_model=list[AssetRead])
def list_assets(db: Session = Depends(get_db)) -> list[AssetRead]:
    return AssetService(db).list_assets()


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, db: Session = Depends(get_db)) -> AssetRead:
    asset = AssetService(db).get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset
