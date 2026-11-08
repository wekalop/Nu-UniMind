"""Health endpoints.

- `GET /health`        liveness: the process is up.
- `GET /health/ready`  readiness: the database answers.
"""

import logging

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


# Body of GET /health.
class HealthResponse(BaseModel):
    status: str
    env: str
    version: str


# Body of GET /health/ready.
class ReadyResponse(BaseModel):
    status: str
    database: str


# GET /health: the process is running.
@router.get("", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(status="ok", env=settings.app_env, version=settings.app_version)


# GET /health/ready: the database answers; returns 503 if it does not.
@router.get("/ready", response_model=ReadyResponse)
def ready() -> ReadyResponse | JSONResponse:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Database not reachable: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ReadyResponse(status="unavailable", database="unreachable").model_dump(),
        )
    return ReadyResponse(status="ok", database="ok")
