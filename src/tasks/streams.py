import asyncio

from sqlalchemy.orm import Session

from src.db.session import SessionLocal
from src.services.stream_service import StreamService
from src.tasks.celery_app import celery_app


@celery_app.task(name="stream.manifest.poll")
def poll_stream_manifest_task(session_id: int) -> dict:
    db: Session = SessionLocal()
    try:
        return asyncio.run(StreamService(db).poll_manifest(session_id))
    finally:
        db.close()


@celery_app.task(name="stream.rebroadcast.scan")
def run_rebroadcast_scan_task(scan_id: int) -> dict:
    db: Session = SessionLocal()
    try:
        return asyncio.run(StreamService(db).run_rebroadcast_scan(scan_id))
    finally:
        db.close()
