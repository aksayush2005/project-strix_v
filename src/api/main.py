from fastapi import APIRouter

from src.api.routes.auth import router as auth_router
from src.api.routes.connectors import router as connectors_router
from src.api.routes.assets import router as assets_router
from src.api.routes.incidents import router as incidents_router
from src.api.routes.policies import router as policies_router
from src.api.routes.scans import router as scans_router
from src.api.routes.streams import router as streams_router
from src.api.routes.analytics import router as analytics_router
from src.api.routes.enforcement import router as enforcement_router

api_router = APIRouter(prefix="/v1")
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(assets_router, prefix="/assets", tags=["assets"])
api_router.include_router(scans_router, prefix="/scans", tags=["scans"])
api_router.include_router(incidents_router, prefix="/incidents", tags=["incidents"])
api_router.include_router(policies_router, prefix="/policies", tags=["policies"])
api_router.include_router(connectors_router, prefix="/connectors", tags=["connectors"])
api_router.include_router(streams_router, prefix="/streams", tags=["streams"])
api_router.include_router(enforcement_router, prefix="/enforcement", tags=["enforcement"])
api_router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
