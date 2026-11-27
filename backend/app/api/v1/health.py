from datetime import UTC, datetime

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.database import check_db_health
from app.core.redis import check_redis_health

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    status: str
    database: str
    redis: str
    market_data_provider: str
    sms_enabled: bool
    timestamp: datetime


@router.get("", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Liveness probe returning service identity without leaking secrets."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check(response: Response) -> ReadinessResponse:
    """Readiness probe verifying PostgreSQL and Redis connectivity."""
    settings = get_settings()
    db_ok = await check_db_health()
    redis_ok = await check_redis_health()
    ready = db_ok and redis_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if ready else "degraded",
        database="ok" if db_ok else "unreachable",
        redis="ok" if redis_ok else "unreachable",
        market_data_provider=settings.market_data_provider,
        sms_enabled=settings.sms_enabled,
        timestamp=datetime.now(UTC),
    )
