from datetime import UTC, datetime

import pandas as pd
from sqlalchemy import and_, asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backtesting.execution_simulator import simulate_strategy_backtest
from app.backtesting.walk_forward import run_walk_forward_backtest
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models import BacktestingRun, Instrument, OHLCVCandle, StrategyDefinition
from app.strategies.engine import STRATEGY_REGISTRY, StrategyEngine


class BacktestingService:
    """Coordinates historical strategy backtesting and persistence."""

    async def execute_backtest_run(
        self,
        session: AsyncSession,
        run: BacktestingRun,
    ) -> BacktestingRun:
        inst = await session.get(Instrument, run.instrument_id)
        defn = await session.get(StrategyDefinition, run.strategy_id)
        if inst is None or defn is None:
            raise NotFoundError("Instrument or strategy not found for backtest run.")

        strategy = STRATEGY_REGISTRY.get(defn.code)
        if strategy is None:
            raise ValidationDomainError(f"Unsupported strategy code '{defn.code}'.")

        run.status = "running"
        await session.commit()

        try:
            candles = list(
                (
                    await session.execute(
                        select(OHLCVCandle)
                        .where(
                            and_(
                                OHLCVCandle.instrument_id == inst.id,
                                OHLCVCandle.timeframe == run.timeframe,
                                OHLCVCandle.candle_time >= run.start_date,
                                OHLCVCandle.candle_time <= run.end_date,
                            )
                        )
                        .order_by(asc(OHLCVCandle.candle_time))
                    )
                )
                .scalars()
                .all()
            )
            if len(candles) < 65:
                raise ValidationDomainError(
                    f"Backtesting requires >= 65 candles; found {len(candles)} for {inst.symbol}."
                )

            df = pd.DataFrame(
                [
                    {
                        "candle_time": c.candle_time,
                        "open": float(c.open),
                        "high": float(c.high),
                        "low": float(c.low),
                        "close": float(c.close),
                        "volume": int(c.volume),
                    }
                    for c in candles
                ]
            )
            cfg = run.configuration or {}
            initial_capital = float(cfg.get("initial_capital", 100_000.0))
            cost_bps = float(cfg.get("transaction_cost_bps", 10.0))
            slippage_bps = float(cfg.get("slippage_bps", 5.0))
            params = cfg.get("strategy_parameters") or defn.parameters

            sim = simulate_strategy_backtest(
                symbol=inst.symbol,
                exchange=inst.exchange,
                timeframe=run.timeframe,
                candles_df=df,
                strategy=strategy,
                parameters=params,
                initial_capital=initial_capital,
                transaction_cost_bps=cost_bps,
                slippage_bps=slippage_bps,
            )
            wf = run_walk_forward_backtest(
                symbol=inst.symbol,
                exchange=inst.exchange,
                timeframe=run.timeframe,
                candles_df=df,
                strategy=strategy,
                parameters=params,
                initial_capital=initial_capital,
                transaction_cost_bps=cost_bps,
                slippage_bps=slippage_bps,
            )

            run.metrics = {**sim["metrics"], "walk_forward": wf}
            run.equity_curve = sim["equity_curve"]
            run.trades = sim["trades"]
            run.status = "completed"
            run.completed_at = datetime.now(UTC)
            await session.commit()
            return run
        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = datetime.now(UTC)
            await session.commit()
            raise

    async def create_run_record(
        self,
        session: AsyncSession,
        instrument: Instrument,
        strategy_code: str,
        timeframe: str,
        start_date: datetime,
        end_date: datetime,
        configuration: dict,
    ) -> BacktestingRun:
        await StrategyEngine().seed_default_strategies(session)
        defn = (
            await session.execute(
                select(StrategyDefinition).where(StrategyDefinition.code == strategy_code)
            )
        ).scalar_one_or_none()
        if defn is None:
            raise NotFoundError(f"Strategy '{strategy_code}' not found.")

        run = BacktestingRun(
            instrument_id=instrument.id,
            strategy_id=defn.id,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            configuration=configuration,
            status="queued",
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)
        return run
