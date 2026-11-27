from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.market_data.calendar import (
    get_holiday_name,
    is_market_open,
    next_market_open_ist,
    to_ist,
)
from app.market_data.factory import get_market_data_provider
from app.market_data.ingestion.service import MarketIngestionService
from app.repositories.market_repo import (
    get_candles_with_indicators,
    get_instrument_by_symbol,
    get_latest_two_candles,
)
from app.schemas.market import (
    CandleOut,
    CandleSeriesOut,
    LatestQuoteOut,
    MarketStatusOut,
)

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/status", response_model=MarketStatusOut)
async def get_market_status() -> MarketStatusOut:
    settings = get_settings()
    provider = get_market_data_provider(settings)
    health = await provider.health_check()
    now_utc = datetime.now(UTC)
    now_ist = to_ist(now_utc)
    open_flag, session_label = is_market_open(now_utc)
    holiday_name = get_holiday_name(now_ist.date())
    next_open = next_market_open_ist(now_utc)

    return MarketStatusOut(
        exchange="NSE/BSE",
        is_open=open_flag,
        session_label=session_label,
        current_ist=now_ist.strftime("%Y-%m-%d %H:%M IST"),
        next_open_ist=next_open.strftime("%Y-%m-%d %H:%M IST"),
        is_holiday=holiday_name is not None,
        holiday_name=holiday_name,
        data_mode=health.data_mode,
        delay_minutes=settings.market_data_delay_minutes,
        provider=health.provider,
        provider_healthy=health.healthy,
    )


@router.get("/{symbol}/candles", response_model=CandleSeriesOut)
async def get_symbol_candles(
    symbol: str,
    timeframe: str = Query(default="1d", pattern="^(1d|15m)$"),
    limit: int = Query(default=200, ge=10, le=1000),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> CandleSeriesOut:
    settings = get_settings()
    inst = await get_instrument_by_symbol(session, symbol)
    if inst is None:
        raise NotFoundError(f"Instrument '{symbol}' not found.")

    rows = await get_candles_with_indicators(
        session=session,
        instrument_id=inst.id,
        timeframe=timeframe,
        limit=limit,
        start_time=start_time,
        end_time=end_time,
    )
    if not rows:
        ingestion = MarketIngestionService(settings=settings)
        await ingestion.ingest_symbol_candles(session, inst, timeframe=timeframe)
        rows = await get_candles_with_indicators(
            session=session,
            instrument_id=inst.id,
            timeframe=timeframe,
            limit=limit,
            start_time=start_time,
            end_time=end_time,
        )

    items = [
        CandleOut(
            candle_time=c.candle_time,
            received_at=c.received_at,
            open=float(c.open),
            high=float(c.high),
            low=float(c.low),
            close=float(c.close),
            volume=c.volume,
            provider=c.provider,
            is_complete=c.is_complete,
            delay_seconds=c.delay_seconds,
            ema_20=float(ind.ema_20) if ind and ind.ema_20 is not None else None,
            ema_50=float(ind.ema_50) if ind and ind.ema_50 is not None else None,
            rsi_14=float(ind.rsi_14) if ind and ind.rsi_14 is not None else None,
            macd=float(ind.macd) if ind and ind.macd is not None else None,
            macd_signal=float(ind.macd_signal) if ind and ind.macd_signal is not None else None,
            macd_hist=float(ind.macd_hist) if ind and ind.macd_hist is not None else None,
            atr_14=float(ind.atr_14) if ind and ind.atr_14 is not None else None,
            volume_sma_20=(
                float(ind.volume_sma_20) if ind and ind.volume_sma_20 is not None else None
            ),
        )
        for c, ind in rows
    ]

    return CandleSeriesOut(
        symbol=inst.symbol,
        exchange=inst.exchange,
        timeframe=timeframe,
        is_delayed=True,
        delay_minutes=settings.market_data_delay_minutes,
        provider=rows[-1][0].provider if rows else settings.market_data_provider,
        items=items,
    )


@router.get("/{symbol}/latest", response_model=LatestQuoteOut)
async def get_symbol_latest(
    symbol: str,
    timeframe: str = Query(default="1d", pattern="^(1d|15m)$"),
    session: AsyncSession = Depends(get_db_session),
) -> LatestQuoteOut:
    settings = get_settings()
    inst = await get_instrument_by_symbol(session, symbol)
    if inst is None:
        raise NotFoundError(f"Instrument '{symbol}' not found.")

    latest = await get_latest_two_candles(session, inst.id, timeframe)
    if not latest:
        ingestion = MarketIngestionService(settings=settings)
        await ingestion.ingest_symbol_candles(session, inst, timeframe=timeframe)
        latest = await get_latest_two_candles(session, inst.id, timeframe)

    if not latest:
        raise ValidationDomainError(f"No market candles available for {inst.symbol}.")

    cur = latest[0]
    prev_close = float(latest[1].close) if len(latest) > 1 else float(cur.open)
    close_val = float(cur.close)
    change = round(close_val - prev_close, 2)
    change_pct = round((change / prev_close) * 100.0, 2) if prev_close else 0.0

    return LatestQuoteOut(
        symbol=inst.symbol,
        exchange=inst.exchange,
        company_name=inst.company_name,
        instrument_type=inst.instrument_type,
        timeframe=timeframe,
        candle_time=cur.candle_time,
        received_at=cur.received_at,
        close=close_val,
        open=float(cur.open),
        high=float(cur.high),
        low=float(cur.low),
        volume=cur.volume,
        change=change,
        change_pct=change_pct,
        provider=cur.provider,
        delay_seconds=cur.delay_seconds,
        is_delayed=True,
        is_mock_data=cur.provider == "mock",
    )
