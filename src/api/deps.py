from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.core.auth import oauth2_scheme, verify_token
from src.db.session import SessionLocal
from src.models.user import User


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    username = verify_token(token)
    if username is None:
        raise credentials_exception
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user


def get_current_user_optional(
    token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)
):
    if token:
        username = verify_token(token)
        if username:
            return db.query(User).filter(User.username == username).first()
    return None


CurrentUser = Annotated[User | None, Depends(get_current_user_optional)]


def get_current_organization(user: User = Depends(get_current_user)) -> str:
    """Get organization ID from current user for multi-tenant filtering."""
    return user.organization_id if user else "default"
