from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.policy import PolicySnapshotRead
from src.services.policy_service import PolicyService

router = APIRouter()


@router.get("/active", response_model=PolicySnapshotRead)
def get_active_policy(db: Session = Depends(get_db)) -> PolicySnapshotRead:
    return PolicyService(db).get_or_create_active_policy()
