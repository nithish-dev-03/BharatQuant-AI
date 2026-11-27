from fastapi import APIRouter, Depends

from app.api.v1 import (
    alerts,
    backtesting,
    forecasts,
    health,
    instruments,
    market,
    settings,
    signals,
    strategies,
    watchlists,
)
from app.core.security import verify_owner_access

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(instruments.router)
api_v1_router.include_router(watchlists.router)
api_v1_router.include_router(market.router)
api_v1_router.include_router(forecasts.router)
api_v1_router.include_router(strategies.router)
api_v1_router.include_router(signals.router)
api_v1_router.include_router(backtesting.router)
api_v1_router.include_router(alerts.router)
api_v1_router.include_router(settings.router)


def protected_dependencies() -> list:
    return [Depends(verify_owner_access)]
