from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backtesting.engine import BacktestingService
from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.core.redis import get_arq_pool
from app.core.security import verify_owner_access
from app.market_data.ingestion.service import MarketIngestionService
from app.models import BacktestingRun, Instrument, StrategyDefinition
from app.repositories.market_repo import get_instrument_by_symbol
from app.schemas.backtesting import BacktestRunOut, BacktestRunRequest

router = APIRouter(prefix="/backtesting", tags=["backtesting"])


def _format_run(run: BacktestingRun, inst: Instrument, defn: StrategyDefinition) -> BacktestRunOut:
    return BacktestRunOut(
        id=run.id,
        symbol=inst.symbol,
        strategy_code=defn.code,
        strategy_name=defn.name,
        timeframe=run.timeframe,
        start_date=run.start_date,
        end_date=run.end_date,
        configuration=run.configuration,
        metrics=run.metrics,
        equity_curve=run.equity_curve,
        trades=run.trades,
        status=run.status,
        error_message=run.error_message,
        created_at=run.created_at,
        completed_at=run.completed_at,
    )


@router.post("/run", response_model=BacktestRunOut, status_code=status.HTTP_202_ACCEPTED)
async def run_backtest(
    payload: BacktestRunRequest,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> BacktestRunOut:
    settings = get_settings()
    inst = await get_instrument_by_symbol(session, payload.symbol)
    if inst is None:
        raise NotFoundError(f"Instrument '{payload.symbol}' not found.")

    end_date = payload.end_date or datetime.now(UTC)
    default_days = 365 if payload.timeframe == "1d" else 30
    start_date = payload.start_date or (end_date - timedelta(days=default_days))

    await MarketIngestionService(settings=settings).ingest_symbol_candles(
        session,
        inst,
        timeframe=payload.timeframe,
        lookback_days=max(default_days, 365 if payload.timeframe == "1d" else 30),
    )

    svc = BacktestingService()
    run = await svc.create_run_record(
        session=session,
        instrument=inst,
        strategy_code=payload.strategy_code,
        timeframe=payload.timeframe,
        start_date=start_date,
        end_date=end_date,
        configuration={
            "initial_capital": payload.initial_capital,
            "transaction_cost_bps": payload.transaction_cost_bps,
            "slippage_bps": payload.slippage_bps,
            "strategy_parameters": payload.strategy_parameters,
        },
    )

    try:
        pool = await get_arq_pool()
        await pool.enqueue_job("run_backtest_job", run.id)
    except Exception:
        await svc.execute_backtest_run(session, run)

    defn = await session.get(StrategyDefinition, run.strategy_id)
    assert defn is not None
    return _format_run(run, inst, defn)


@router.get("/runs", response_model=list[BacktestRunOut])
async def list_backtest_runs(
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_db_session),
) -> list[BacktestRunOut]:
    stmt = (
        select(BacktestingRun, Instrument, StrategyDefinition)
        .join(Instrument, Instrument.id == BacktestingRun.instrument_id)
        .join(StrategyDefinition, StrategyDefinition.id == BacktestingRun.strategy_id)
        .order_by(desc(BacktestingRun.created_at), desc(BacktestingRun.id))
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    return [_format_run(run, inst, defn) for run, inst, defn in rows]


@router.get("/runs/{run_id}", response_model=BacktestRunOut)
async def get_backtest_run(
    run_id: int,
    session: AsyncSession = Depends(get_db_session),
) -> BacktestRunOut:
    run = await session.get(BacktestingRun, run_id)
    if run is None:
        raise NotFoundError(f"Backtest run {run_id} not found.")
    inst = await session.get(Instrument, run.instrument_id)
    defn = await session.get(StrategyDefinition, run.strategy_id)
    assert inst is not None and defn is not None
    return _format_run(run, inst, defn)
