from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.schemas.incident import ResponseActionRead
from src.services.enforcement_service import EnforcementService

router = APIRouter()


@router.get("/actions", response_model=list[ResponseActionRead])
def list_actions(db: Session = Depends(get_db)) -> list[ResponseActionRead]:
    return EnforcementService(db).list_actions()


@router.get("/actions/{action_id}", response_model=ResponseActionRead)
def get_action(action_id: int, db: Session = Depends(get_db)) -> ResponseActionRead:
    return EnforcementService(db).get_action(action_id)
