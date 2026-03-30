import asyncio

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.stream import (
    ManifestPollResult,
    RebroadcastCandidateRead,
    RebroadcastScanCreate,
    RebroadcastScanRead,
    StreamEventCreate,
    StreamEventRead,
    StreamSegmentRead,
    StreamSessionCreate,
    StreamSessionRead,
)
from src.services.stream_service import StreamService

router = APIRouter()


@router.post("/events", response_model=StreamEventRead, status_code=status.HTTP_201_CREATED)
def create_event(payload: StreamEventCreate, db: Session = Depends(get_db)) -> StreamEventRead:
    return StreamService(db).create_event(payload)


@router.get("/events", response_model=list[StreamEventRead])
def list_events(db: Session = Depends(get_db)) -> list[StreamEventRead]:
    return StreamService(db).list_events()


@router.post("/sessions", response_model=StreamSessionRead, status_code=status.HTTP_201_CREATED)
def create_session(payload: StreamSessionCreate, db: Session = Depends(get_db)) -> StreamSessionRead:
    return StreamService(db).create_session(payload)


@router.get("/sessions", response_model=list[StreamSessionRead])
def list_sessions(event_id: int | None = None, db: Session = Depends(get_db)) -> list[StreamSessionRead]:
    return StreamService(db).list_sessions(event_id=event_id)


@router.post("/sessions/{session_id}/poll", response_model=ManifestPollResult)
def poll_manifest(session_id: int, db: Session = Depends(get_db)) -> ManifestPollResult:
    return ManifestPollResult(**asyncio.run(StreamService(db).poll_manifest(session_id)))


@router.get("/sessions/{session_id}/segments", response_model=list[StreamSegmentRead])
def list_segments(session_id: int, db: Session = Depends(get_db)) -> list[StreamSegmentRead]:
    return StreamService(db).list_segments(session_id)


@router.post("/rebroadcast-scans", response_model=RebroadcastScanRead, status_code=status.HTTP_201_CREATED)
def create_rebroadcast_scan(payload: RebroadcastScanCreate, db: Session = Depends(get_db)) -> RebroadcastScanRead:
    return StreamService(db).create_rebroadcast_scan(payload)


@router.post("/rebroadcast-scans/{scan_id}/run", response_model=RebroadcastScanRead)
def run_rebroadcast_scan(scan_id: int, db: Session = Depends(get_db)) -> RebroadcastScanRead:
    service = StreamService(db)
    asyncio.run(service.run_rebroadcast_scan(scan_id))
    return service.get_rebroadcast_scan(scan_id)


@router.get("/rebroadcast-scans/{scan_id}/candidates", response_model=list[RebroadcastCandidateRead])
def list_rebroadcast_candidates(scan_id: int, db: Session = Depends(get_db)) -> list[RebroadcastCandidateRead]:
    return StreamService(db).list_rebroadcast_candidates(scan_id)
