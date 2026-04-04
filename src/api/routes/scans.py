from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.scan import ScanJobCreate, ScanJobRead, ScanObservationRead
from src.services.scan_service import ScanService

router = APIRouter()


@router.post("", response_model=ScanJobRead, status_code=status.HTTP_201_CREATED)
def create_scan(payload: ScanJobCreate, db: Session = Depends(get_db)) -> ScanJobRead:
    return ScanService(db).create_scan(payload)


@router.post(
    "/run",
    response_model=ScanJobRead,
    status_code=status.HTTP_201_CREATED,
    summary="Start a monitoring and matching scan job",
    description="Canonical README endpoint: POST /api/scans/run",
)
def run_scan(payload: ScanJobCreate, db: Session = Depends(get_db)) -> ScanJobRead:
    """Alias matching the README spec: POST /api/scans/run"""
    return ScanService(db).create_scan(payload)


@router.get("", response_model=list[ScanJobRead])
def list_scans(db: Session = Depends(get_db)) -> list[ScanJobRead]:
    return ScanService(db).list_scans()


@router.get("/{scan_id}", response_model=ScanJobRead)
def get_scan(scan_id: int, db: Session = Depends(get_db)) -> ScanJobRead:
    scan = ScanService(db).get_scan(scan_id)
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan not found")
    return scan


@router.get("/{scan_id}/observations", response_model=list[ScanObservationRead])
def get_scan_observations(scan_id: int, db: Session = Depends(get_db)) -> list[ScanObservationRead]:
    return ScanService(db).list_observations(scan_id)
