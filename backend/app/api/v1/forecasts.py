from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.core.redis import get_arq_pool
from app.core.security import verify_owner_access
from app.forecasting.timesfm.config import get_profile_config
from app.forecasting.timesfm.schemas import (
    ForecastBundleOut,
    ForecastJobQueuedOut,
    ForecastRunRequest,
)
from app.forecasting.timesfm.service import ForecastingService
from app.market_data.ingestion.service import MarketIngestionService
from app.repositories.market_repo import get_instrument_by_symbol

router = APIRouter(prefix="/forecasts", tags=["forecasts"])


@router.get("/{symbol}", response_model=ForecastBundleOut | None)
async def get_latest_symbol_forecast(
    symbol: str,
    timeframe: str = Query(default="1d", pattern="^(1d|15m)$"),
    session: AsyncSession = Depends(get_db_session),
) -> ForecastBundleOut | None:
    inst = await get_instrument_by_symbol(session, symbol)
    if inst is None:
        raise NotFoundError(f"Instrument '{symbol}' not found.")
    svc = ForecastingService()
    return await svc.get_latest_forecast(session, inst, timeframe=timeframe)


@router.post(
    "/{symbol}/run",
    response_model=ForecastJobQueuedOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def enqueue_symbol_forecast(
    symbol: str,
    payload: ForecastRunRequest,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> ForecastJobQueuedOut:
    settings = get_settings()
    inst = await get_instrument_by_symbol(session, symbol)
    if inst is None:
        raise NotFoundError(f"Instrument '{symbol}' not found.")

    profile = get_profile_config(payload.timeframe, settings)
    horizon = payload.horizon or profile.supported_horizons[-1]

    # Ensure candles exist before background inference
    await MarketIngestionService(settings=settings).ingest_symbol_candles(
        session, inst, timeframe=payload.timeframe
    )

    try:
        pool = await get_arq_pool()
        job = await pool.enqueue_job(
            "run_forecast_job",
            inst.symbol,
            payload.timeframe,
            horizon,
            payload.run_evaluation,
        )
        return ForecastJobQueuedOut(
            job_id=job.job_id if job else f"queued-{inst.symbol}-{payload.timeframe}",
            symbol=inst.symbol,
            timeframe=payload.timeframe,
            horizon=horizon,
            status="queued",
        )
    except Exception:
        # In testing or when Redis worker is offline, execute lightweight fallback inline
        if not settings.timesfm_load_real_weights:
            bundle = await ForecastingService(settings=settings).generate_forecast_for_instrument(
                session=session,
                instrument=inst,
                timeframe=payload.timeframe,
                horizon=horizon,
                run_evaluation=payload.run_evaluation,
            )
            return ForecastJobQueuedOut(
                job_id=f"inline-{inst.symbol}-{payload.timeframe}",
                symbol=bundle.symbol,
                timeframe=bundle.timeframe,
                horizon=bundle.horizon,
                status="completed",
            )
        raise
