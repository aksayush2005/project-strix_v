from contextlib import asynccontextmanager
from pathlib import Path
import logging
from datetime import datetime
import uuid

from fastapi import FastAPI, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from src.api.main import api_router
from src.core.config import settings
from src.core.exceptions import (
    AegisGuardException,
    aegisguard_exception_handler,
    generic_exception_handler,
    database_exception_handler,
    validation_exception_handler,
)
from src.db.session import SessionLocal, initialize_database
from src.services.policy_service import PolicyService
from src.api.deps import get_db
# Import all models BEFORE initialize_database() to ensure schema is recognized
from src.models.base import Base
from src.models.user import User  # noqa: F401
from src.models.asset import Asset  # noqa: F401
from src.models.incident import Incident, EnforcementAction, Evidence  # noqa: F401
from src.models.organization import Organization  # noqa: F401
from src.models.scan import ScanJob, ScanObservation  # noqa: F401
from src.models.stream import StreamSession, StreamSegment, StreamEvent, RebroadcastScan, RebroadcastCandidate  # noqa: F401
from src.models.policy import PolicySnapshot  # noqa: F401

BASE_DIR = Path(__file__).resolve().parent.parent

logging.basicConfig(
    level=logging.INFO if settings.app_env == "production" else logging.DEBUG,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle events."""
    logger.info("Starting AegisGuard++ service")
    initialize_database()
    db = SessionLocal()
    try:
        PolicyService(db).get_or_create_active_policy()
        logger.info("Active policy initialized")
    finally:
        db.close()
    yield
    logger.info("Shutting down AegisGuard++ service")

app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    summary="AI-Native Cross-Platform Digital Media Protection for Sports Organizations",
    description="""
AegisGuard++ – Protect → Monitor → Detect → Attribute → Respond → Learn

Full protection pipeline for official sports media across the internet.
Combines forensic watermarking, multimodal fingerprinting, cross-platform monitoring,
and evidence-based misuse scoring with enforcement workflow support.
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    max_age=3600,
)


# Request ID middleware for tracing
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add request ID to all requests for tracing."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# Register exception handlers
app.add_exception_handler(AegisGuardException, aegisguard_exception_handler)
app.add_exception_handler(ValidationError, validation_exception_handler)
app.add_exception_handler(SQLAlchemyError, database_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)


@app.get("/health", summary="Health check", tags=["health"])
def healthcheck(db: Session = Depends(get_db)) -> dict:
    """
    Health check endpoint (README Section 12).
    
    Returns service status and component health.
    """
    try:
        # Test database connection
        from src.models.asset import Asset
        db.query(Asset).first()
        db_status = "ok"
    except Exception as e:
        logger.error("Health check: Database error: %s", str(e))
        db_status = "error"
    
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "service": settings.app_name,
        "version": "0.2.0",
        "environment": settings.app_env,
        "database": db_status,
        "timestamp": datetime.utcnow().isoformat(),
        "pipeline": "protect → monitor → detect → attribute → respond → learn",
    }


@app.get("/status", summary="Detailed service status", tags=["health"])
def service_status(db: Session = Depends(get_db)) -> dict:
    """
    Detailed service status including agent and layer information.
    """
    from src.models.asset import Asset
    from src.models.incident import Incident
    from src.models.scan import ScanJob
    
    try:
        asset_count = db.query(Asset).count()
        incident_count = db.query(Incident).count()
        scan_count = db.query(ScanJob).count()
    except Exception as e:
        logger.error("Status check error: %s", str(e))
        return {
            "status": "error",
            "error": str(e),
        }
    
    return {
        "status": "operational",
        "service": settings.app_name,
        "environment": settings.app_env,
        "timestamp": datetime.utcnow().isoformat(),
        "architecture": {
            "layers": {
                "ingestion": "operational (Capture Agent)",
                "protection": "operational (Protection + Fingerprint Agents)",
                "monitoring": "operational (Scout Agent)",
                "matching": "operational",
                "decision": "operational (Judge Agent)",
                "response": "operational (Response Agent)",
                "learning": "operational (Learning Agent)",
            },
            "agents": [
                "Capture Agent",
                "Protection Agent",
                "Fingerprint Agent",
                "Scout Agent",
                "Judge Agent",
                "Response Agent",
                "Learning Agent",
            ],
        },
        "database": {
            "status": "connected",
            "assets": asset_count,
            "incidents": incident_count,
            "scans": scan_count,
        },
        "pipeline": "protect → monitor → detect → attribute → respond → learn",
    }


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    """Root endpoint with service status and links."""
    return FileResponse(BASE_DIR / "dashboard.html")


@app.get("/organizations", include_in_schema=False)
def organizations_page() -> FileResponse:
    """Organizations management dashboard."""
    return FileResponse(BASE_DIR / "organizations.html")


app.mount("/static", StaticFiles(directory=BASE_DIR), name="static")
app.include_router(api_router, prefix="/api")
