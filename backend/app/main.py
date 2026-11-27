import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import dispose_db, get_session_factory
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.redis import close_redis
from app.market_data.ingestion.service import MarketIngestionService
from app.strategies.engine import StrategyEngine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.validate_startup()
    if settings.app_env != "testing":
        try:
            async with get_session_factory()() as session:
                await MarketIngestionService(
                    settings=settings
                ).sync_instruments_and_default_watchlist(session)
                await StrategyEngine().seed_default_strategies(session)
        except Exception as exc:
            logger.warning("Startup instrument sync skipped: %s", exc)
    yield
    await close_redis()
    await dispose_db()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Read-only Indian stock market AI research and technical analysis platform. "
            "Does not connect to any brokerage or execute orders."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def limit_request_size(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > settings.max_request_body_bytes:
            return JSONResponse(
                status_code=413,
                content={
                    "error": {"code": "PAYLOAD_TOO_LARGE", "message": "Request body too large"}
                },
            )
        return await call_next(request)

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    return app


app = create_app()
