from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import settings
from src.models.base import Base
# Import all models to register them with SQLAlchemy before create_all()
from src.models.user import User  # noqa: F401
from src.models.asset import Asset  # noqa: F401
from src.models.incident import Incident, EnforcementAction, Evidence  # noqa: F401
from src.models.organization import Organization  # noqa: F401
from src.models.scan import ScanJob, ScanObservation  # noqa: F401
from src.models.stream import StreamSession, StreamSegment, StreamEvent, RebroadcastScan, RebroadcastCandidate  # noqa: F401
from src.models.policy import PolicySnapshot  # noqa: F401


def _connect_args() -> dict:
    if settings.database_url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


engine = create_engine(settings.database_url, future=True, connect_args=_connect_args())
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    
    with SessionLocal() as db:
        from src.models.user import User
        from src.core.auth import get_password_hash
        try:
            admin = db.query(User).filter(User.username == "admin").first()
            if not admin:
                db.add(User(
                    username="admin",
                    hashed_password=get_password_hash("secret"),
                    organization_id="default"
                ))
                db.commit()
        except Exception as e:
            print(f"Warning: Could not initialize admin user: {e}")
            db.rollback()
