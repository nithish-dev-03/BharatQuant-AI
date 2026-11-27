import logging

from sqlalchemy import select

from app.core.database import get_session_factory
from app.market_data.calendar import is_market_open
from app.market_data.ingestion.service import MarketIngestionService
from app.models import Instrument

logger = logging.getLogger(__name__)


async def sync_instruments_job(_ctx: dict) -> int:
    async with get_session_factory()() as session:
        instruments = await MarketIngestionService().sync_instruments_and_default_watchlist(session)
        return len(instruments)


async def ingest_market_data_job(_ctx: dict, timeframe: str = "15m", force: bool = False) -> int:
    open_flag, reason = is_market_open()
    if timeframe == "15m" and not open_flag and not force:
        logger.info("Skipping 15m ingestion outside NSE/BSE hours: %s", reason)
        return 0

    svc = MarketIngestionService()
    total_inserted = 0
    async with get_session_factory()() as session:
        instruments = list(
            (await session.execute(select(Instrument).where(Instrument.is_active.is_(True))))
            .scalars()
            .all()
        )
        for inst in instruments:
            total_inserted += await svc.ingest_symbol_candles(session, inst, timeframe=timeframe)
    return total_inserted
