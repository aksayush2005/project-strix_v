from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get("/stats")
def get_system_stats(db: Session = Depends(get_db)):
    return AnalyticsService(db).get_system_stats()