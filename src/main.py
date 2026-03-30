from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.main import api_router
from src.core.config import settings
from src.db.session import SessionLocal, initialize_database
from src.services.policy_service import PolicyService

BASE_DIR = Path(__file__).resolve().parent.parent

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    summary="Agentic reinforcement-learned digital media protection backend",
)


@app.on_event("startup")
def on_startup() -> None:
    initialize_database()
    db = SessionLocal()
    try:
        PolicyService(db).get_or_create_active_policy()
    finally:
        db.close()


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "environment": settings.app_env}


@app.get("/", include_in_schema=False)
def website() -> FileResponse:
    return FileResponse(BASE_DIR / "index.html")


app.mount("/static", StaticFiles(directory=BASE_DIR), name="static")
app.include_router(api_router, prefix="/api")
