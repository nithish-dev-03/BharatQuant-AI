from datetime import UTC, datetime

from sqlalchemy import and_, asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.market_data.base import NormalizedCandle, NormalizedInstrument
from app.models import (
    Instrument,
    MarketDataIngestionRun,
    OHLCVCandle,
    StrategySignal,
    TechnicalIndicatorSnapshot,
    Watchlist,
    WatchlistItem,
)


async def upsert_instruments(
    session: AsyncSession, instruments: list[NormalizedInstrument]
) -> list[Instrument]:
    result_rows: list[Instrument] = []
    for item in instruments:
        stmt = select(Instrument).where(
            and_(Instrument.exchange == item.exchange, Instrument.symbol == item.symbol)
        )
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            obj = Instrument(
                symbol=item.symbol,
                exchange=item.exchange,
                company_name=item.company_name,
                instrument_type=item.instrument_type,
                sector=item.sector,
                is_active=item.is_active,
            )
            session.add(obj)
            await session.flush()
            result_rows.append(obj)
        else:
            existing.company_name = item.company_name
            existing.instrument_type = item.instrument_type
            existing.sector = item.sector
            existing.is_active = item.is_active
            result_rows.append(existing)
    await session.commit()
    return result_rows


async def list_instruments(
    session: AsyncSession,
    search: str | None = None,
    exchange: str | None = None,
    instrument_type: str | None = None,
    active_only: bool = True,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Instrument], int]:
    conditions = []
    if active_only:
        conditions.append(Instrument.is_active.is_(True))
    if exchange:
        conditions.append(Instrument.exchange == exchange.upper())
    if instrument_type:
        conditions.append(Instrument.instrument_type == instrument_type.upper())
    if search:
        term = f"%{search.strip()}%"
        conditions.append(Instrument.symbol.ilike(term) | Instrument.company_name.ilike(term))

    where_clause = and_(*conditions) if conditions else True
    count_stmt = select(func.count(Instrument.id)).where(where_clause)
    total = int((await session.execute(count_stmt)).scalar_one())

    stmt = (
        select(Instrument)
        .where(where_clause)
        .order_by(asc(Instrument.instrument_type), asc(Instrument.symbol))
        .limit(limit)
        .offset(offset)
    )
    items = list((await session.execute(stmt)).scalars().all())
    return items, total


async def get_instrument_by_symbol(
    session: AsyncSession, symbol: str, exchange: str | None = None
) -> Instrument | None:
    conditions = [func.upper(Instrument.symbol) == symbol.strip().upper()]
    if exchange:
        conditions.append(func.upper(Instrument.exchange) == exchange.strip().upper())
    stmt = select(Instrument).where(and_(*conditions))
    return (await session.execute(stmt)).scalar_one_or_none()


async def bulk_insert_candles_idempotent(
    session: AsyncSession,
    instrument_id: int,
    candles: list[NormalizedCandle],
) -> int:
    """Insert candles idempotently across both PostgreSQL and SQLite."""
    if not candles:
        return 0
    candle_times = [c.candle_time for c in candles]
    timeframe = candles[0].timeframe
    provider = candles[0].provider

    existing_stmt = select(OHLCVCandle.candle_time).where(
        and_(
            OHLCVCandle.instrument_id == instrument_id,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.provider == provider,
            OHLCVCandle.candle_time.in_(candle_times),
        )
    )
    existing_times = {
        ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts.astimezone(UTC)
        for ts in (await session.execute(existing_stmt)).scalars().all()
    }

    inserted = 0
    for c in candles:
        ct = c.candle_time.replace(tzinfo=UTC) if c.candle_time.tzinfo is None else c.candle_time
        if ct in existing_times:
            continue
        session.add(
            OHLCVCandle(
                instrument_id=instrument_id,
                timeframe=c.timeframe,
                candle_time=ct,
                open=c.open,
                high=c.high,
                low=c.low,
                close=c.close,
                volume=c.volume,
                provider=c.provider,
                received_at=c.received_at,
                is_complete=c.is_complete,
                delay_seconds=c.delay_seconds,
            )
        )
        existing_times.add(ct)
        inserted += 1

    await session.commit()
    return inserted


async def get_candles_with_indicators(
    session: AsyncSession,
    instrument_id: int,
    timeframe: str,
    limit: int = 250,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
) -> list[tuple[OHLCVCandle, TechnicalIndicatorSnapshot | None]]:
    conditions = [
        OHLCVCandle.instrument_id == instrument_id,
        OHLCVCandle.timeframe == timeframe,
    ]
    if start_time:
        conditions.append(OHLCVCandle.candle_time >= start_time)
    if end_time:
        conditions.append(OHLCVCandle.candle_time <= end_time)

    stmt = (
        select(OHLCVCandle, TechnicalIndicatorSnapshot)
        .outerjoin(
            TechnicalIndicatorSnapshot,
            and_(
                TechnicalIndicatorSnapshot.instrument_id == OHLCVCandle.instrument_id,
                TechnicalIndicatorSnapshot.timeframe == OHLCVCandle.timeframe,
                TechnicalIndicatorSnapshot.candle_time == OHLCVCandle.candle_time,
            ),
        )
        .where(and_(*conditions))
        .order_by(desc(OHLCVCandle.candle_time))
        .limit(limit)
    )
    rows = list((await session.execute(stmt)).all())
    rows.reverse()
    return [(row[0], row[1]) for row in rows]


async def get_latest_two_candles(
    session: AsyncSession, instrument_id: int, timeframe: str
) -> list[OHLCVCandle]:
    stmt = (
        select(OHLCVCandle)
        .where(
            and_(
                OHLCVCandle.instrument_id == instrument_id,
                OHLCVCandle.timeframe == timeframe,
            )
        )
        .order_by(desc(OHLCVCandle.candle_time))
        .limit(2)
    )
    return list((await session.execute(stmt)).scalars().all())


async def create_ingestion_run(
    session: AsyncSession,
    provider: str,
    symbol: str,
    timeframe: str,
    start_time: datetime,
    end_time: datetime,
) -> MarketDataIngestionRun:
    run = MarketDataIngestionRun(
        provider=provider,
        symbol=symbol,
        timeframe=timeframe,
        start_time=start_time,
        end_time=end_time,
        status="running",
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run


async def finish_ingestion_run(
    session: AsyncSession,
    run: MarketDataIngestionRun,
    received: int,
    inserted: int,
    rejected: int,
    status: str = "completed",
    error_message: str | None = None,
) -> None:
    run.records_received = received
    run.records_inserted = inserted
    run.records_rejected = rejected
    run.status = status
    run.error_message = error_message
    run.completed_at = datetime.now(UTC)
    await session.commit()


async def get_or_create_default_watchlist(session: AsyncSession) -> Watchlist:
    stmt = select(Watchlist).order_by(asc(Watchlist.id)).limit(1)
    wl = (await session.execute(stmt)).scalar_one_or_none()
    if wl is None:
        wl = Watchlist(
            name="Core NSE Watchlist",
            description="Default monitored Indian indices and large-cap NSE equities",
        )
        session.add(wl)
        await session.commit()
        await session.refresh(wl)
    return wl


async def get_watchlist_items(session: AsyncSession, watchlist_id: int) -> list[dict]:
    stmt = (
        select(WatchlistItem, Instrument)
        .join(Instrument, Instrument.id == WatchlistItem.instrument_id)
        .where(WatchlistItem.watchlist_id == watchlist_id)
        .order_by(asc(Instrument.instrument_type), asc(Instrument.symbol))
    )
    rows = (await session.execute(stmt)).all()
    items: list[dict] = []
    for wl_item, inst in rows:
        latest_candles = await get_latest_two_candles(session, inst.id, "1d")
        latest_close = float(latest_candles[0].close) if latest_candles else None
        change_pct = None
        if len(latest_candles) == 2 and latest_candles[1].close > 0:
            prev_c = float(latest_candles[1].close)
            change_pct = round(((latest_close - prev_c) / prev_c) * 100.0, 2)

        sig_stmt = (
            select(StrategySignal)
            .where(StrategySignal.instrument_id == inst.id)
            .order_by(desc(StrategySignal.generated_at))
            .limit(1)
        )
        latest_sig = (await session.execute(sig_stmt)).scalar_one_or_none()

        items.append(
            {
                "item_id": wl_item.id,
                "instrument_id": inst.id,
                "symbol": inst.symbol,
                "exchange": inst.exchange,
                "company_name": inst.company_name,
                "instrument_type": inst.instrument_type,
                "sector": inst.sector,
                "latest_close": latest_close,
                "change_pct": change_pct,
                "candle_time": latest_candles[0].candle_time if latest_candles else None,
                "delay_seconds": latest_candles[0].delay_seconds if latest_candles else None,
                "latest_signal": latest_sig.signal if latest_sig else None,
                "latest_trend": latest_sig.trend if latest_sig else None,
            }
        )
    return items
