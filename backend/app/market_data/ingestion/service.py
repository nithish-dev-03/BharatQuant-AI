from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.market_data.base import MarketDataProvider
from app.market_data.factory import get_market_data_provider
from app.market_data.ingestion.validation import validate_candles
from app.models import Instrument, WatchlistItem
from app.repositories.market_repo import (
    bulk_insert_candles_idempotent,
    create_ingestion_run,
    finish_ingestion_run,
    get_or_create_default_watchlist,
    upsert_instruments,
)

DEFAULT_WATCHLIST_SYMBOLS = [
    "NIFTY 50",
    "SENSEX",
    "RELIANCE",
    "TCS",
    "HDFCBANK",
    "INFY",
    "ICICIBANK",
    "SBIN",
    "BHARTIARTL",
    "ITC",
    "LT",
    "TATAMOTORS",
]


class MarketIngestionService:
    """Coordinates market data synchronization, validation, and idempotent persistence."""

    def __init__(
        self,
        provider: MarketDataProvider | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = provider or get_market_data_provider(self.settings)

    async def sync_instruments_and_default_watchlist(
        self, session: AsyncSession
    ) -> list[Instrument]:
        normalized = await self.provider.get_instruments()
        instruments = await upsert_instruments(session, normalized)
        wl = await get_or_create_default_watchlist(session)

        existing_ids = set(
            (
                await session.execute(
                    select(WatchlistItem.instrument_id).where(WatchlistItem.watchlist_id == wl.id)
                )
            )
            .scalars()
            .all()
        )
        if not existing_ids:
            for inst in instruments:
                if inst.symbol in DEFAULT_WATCHLIST_SYMBOLS:
                    session.add(WatchlistItem(watchlist_id=wl.id, instrument_id=inst.id))
            await session.commit()

        return instruments

    async def ingest_symbol_candles(
        self,
        session: AsyncSession,
        instrument: Instrument,
        timeframe: str,
        lookback_days: int | None = None,
    ) -> int:
        days = lookback_days or (365 if timeframe == "1d" else 30)
        end_time = datetime.now(UTC)
        start_time = end_time - timedelta(days=days)

        run = await create_ingestion_run(
            session=session,
            provider=self.provider.provider_name,
            symbol=instrument.symbol,
            timeframe=timeframe,
            start_time=start_time,
            end_time=end_time,
        )
        try:
            raw_candles = await self.provider.get_historical_candles(
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                timeframe=timeframe,
                start_time=start_time,
                end_time=end_time,
            )
            summary = validate_candles(raw_candles)
            inserted = await bulk_insert_candles_idempotent(
                session=session,
                instrument_id=instrument.id,
                candles=summary.valid_candles,
            )
            await finish_ingestion_run(
                session=session,
                run=run,
                received=len(raw_candles),
                inserted=inserted,
                rejected=summary.rejected_count,
                status="completed",
            )
            return inserted
        except Exception as exc:
            await finish_ingestion_run(
                session=session,
                run=run,
                received=0,
                inserted=0,
                rejected=0,
                status="failed",
                error_message=str(exc),
            )
            raise
