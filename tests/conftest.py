import os
import sys
from pathlib import Path

# Ensure that src is importable in test runs without requiring installation
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_aegisguard.db"
os.environ["CELERY_BROKER_URL"] = "redis://localhost:6379/0"
os.environ["CELERY_RESULT_BACKEND"] = "redis://localhost:6379/1"

import pytest
from fastapi.testclient import TestClient

from src.db.session import Base, SessionLocal, engine
from src.main import app
from src.services.policy_service import PolicyService


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    PolicyService(db).get_or_create_active_policy()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    return TestClient(app)
