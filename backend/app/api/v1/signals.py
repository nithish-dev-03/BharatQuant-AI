from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.core.security import verify_owner_access
from app.indicators.service import recalculate_indicators_for_instrument
from app.market_data.ingestion.service import MarketIngestionService
from app.models import Instrument, StrategyDefinition, StrategySignal
from app.repositories.market_repo import get_instrument_by_symbol
from app.schemas.strategies import EvaluateSignalsIn, StrategySignalOut
from app.strategies.engine import StrategyEngine

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get("", response_model=list[StrategySignalOut])
async def list_signals(
    symbol: str | None = Query(default=None),
    timeframe: str | None = Query(default=None),
    signal: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db_session),
) -> list[StrategySignalOut]:
    conditions = []
    if symbol:
        conditions.append(func.upper(Instrument.symbol) == symbol.strip().upper())
    if timeframe:
        conditions.append(StrategySignal.timeframe == timeframe)
    if signal:
        conditions.append(StrategySignal.signal == signal)

    stmt = (
        select(StrategySignal, Instrument, StrategyDefinition)
        .join(Instrument, Instrument.id == StrategySignal.instrument_id)
        .join(StrategyDefinition, StrategyDefinition.id == StrategySignal.strategy_id)
        .where(and_(*conditions) if conditions else True)
        .order_by(desc(StrategySignal.generated_at), desc(StrategySignal.id))
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    return [
        StrategySignalOut(
            id=sig.id,
            symbol=inst.symbol,
            exchange=inst.exchange,
            strategy_code=defn.code,
            strategy_name=defn.name,
            strategy_version=sig.strategy_version,
            timeframe=sig.timeframe,
            signal=sig.signal,
            trend=sig.trend,
            risk_level=sig.risk_level,
            reasons=list(sig.reasons),
            indicator_snapshot=dict(sig.indicator_snapshot),
            forecast_direction=sig.forecast_direction,
            generated_at=sig.generated_at,
            data_cutoff=sig.data_cutoff,
        )
        for sig, inst, defn in rows
    ]


@router.post("/evaluate", response_model=list[StrategySignalOut])
async def evaluate_signals_now(
    payload: EvaluateSignalsIn,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> list[StrategySignalOut]:
    engine = StrategyEngine()
    ingestion = MarketIngestionService()

    if payload.symbol:
        inst = await get_instrument_by_symbol(session, payload.symbol)
        if inst is None:
            raise NotFoundError(f"Instrument '{payload.symbol}' not found.")
        targets = [inst]
    else:
        targets = list(
            (
                await session.execute(
                    select(Instrument).where(Instrument.is_active.is_(True)).limit(15)
                )
            )
            .scalars()
            .all()
        )

    for inst in targets:
        await ingestion.ingest_symbol_candles(session, inst, timeframe=payload.timeframe)
        await recalculate_indicators_for_instrument(session, inst.id, payload.timeframe)
        await engine.evaluate_instrument(session, inst, timeframe=payload.timeframe, persist=True)

    return await list_signals(
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        signal=None,
        limit=30,
        session=session,
    )
