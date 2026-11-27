import logging

from sqlalchemy import select

from app.core.database import get_session_factory
from app.forecasting.timesfm.service import ForecastingService
from app.models import Instrument
from app.repositories.market_repo import get_instrument_by_symbol

logger = logging.getLogger(__name__)


async def run_forecast_job(
    _ctx: dict,
    symbol: str,
    timeframe: str = "1d",
    horizon: int = 5,
    run_evaluation: bool = True,
) -> str:
    async with get_session_factory()() as session:
        inst = await get_instrument_by_symbol(session, symbol)
        if inst is None:
            logger.warning("Forecast job skipped: instrument %s not found", symbol)
            return "not_found"
        bundle = await ForecastingService().generate_forecast_for_instrument(
            session=session,
            instrument=inst,
            timeframe=timeframe,
            horizon=horizon,
            run_evaluation=run_evaluation,
        )
        return f"completed:{bundle.symbol}:{bundle.timeframe}"


async def scheduled_batch_forecast_job(_ctx: dict, timeframe: str = "1d") -> int:
    svc = ForecastingService()
    count = 0
    async with get_session_factory()() as session:
        instruments = list(
            (await session.execute(select(Instrument).where(Instrument.is_active.is_(True))))
            .scalars()
            .all()
        )
        for inst in instruments:
            try:
                await svc.generate_forecast_for_instrument(session, inst, timeframe=timeframe)
                count += 1
            except Exception as exc:
                logger.warning("Forecast failed for %s (%s): %s", inst.symbol, timeframe, exc)
    return count
