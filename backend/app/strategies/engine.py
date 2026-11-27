from datetime import UTC, datetime

import pandas as pd
from sqlalchemy import and_, asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.indicators.service import compute_indicator_dataframe
from app.models import Forecast, Instrument, OHLCVCandle, StrategyDefinition, StrategySignal
from app.strategies.base import StrategyContext, StrategyEvaluationResult, TradingStrategy
from app.strategies.breakout import VolumeBreakoutStrategy
from app.strategies.momentum import MomentumStrategy
from app.strategies.trend_following import TrendFollowingStrategy

STRATEGY_REGISTRY: dict[str, TradingStrategy] = {
    "trend_following": TrendFollowingStrategy(),
    "momentum": MomentumStrategy(),
    "volume_breakout": VolumeBreakoutStrategy(),
}


class StrategyEngine:
    """Seeds strategy definitions and evaluates/persists rule-based signals."""

    async def seed_default_strategies(self, session: AsyncSession) -> list[StrategyDefinition]:
        definitions: list[StrategyDefinition] = []
        for code, strat in STRATEGY_REGISTRY.items():
            existing = (
                await session.execute(
                    select(StrategyDefinition).where(StrategyDefinition.code == code)
                )
            ).scalar_one_or_none()
            if existing is None:
                existing = StrategyDefinition(
                    code=strat.code,
                    name=strat.name,
                    description=strat.description,
                    version=strat.version,
                    parameters=dict(strat.default_parameters),
                    enabled=True,
                )
                session.add(existing)
                await session.flush()
            definitions.append(existing)
        await session.commit()
        return definitions

    async def evaluate_instrument(
        self,
        session: AsyncSession,
        instrument: Instrument,
        timeframe: str = "1d",
        persist: bool = True,
    ) -> list[StrategyEvaluationResult]:
        definitions = await self.seed_default_strategies(session)

        candles = list(
            (
                await session.execute(
                    select(OHLCVCandle)
                    .where(
                        and_(
                            OHLCVCandle.instrument_id == instrument.id,
                            OHLCVCandle.timeframe == timeframe,
                        )
                    )
                    .order_by(asc(OHLCVCandle.candle_time))
                )
            )
            .scalars()
            .all()
        )
        if not candles:
            return []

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
        ind_df = compute_indicator_dataframe(df)
        last_candle = candles[-1]

        latest_fc = (
            await session.execute(
                select(Forecast)
                .where(
                    and_(
                        Forecast.instrument_id == instrument.id,
                        Forecast.timeframe == timeframe,
                    )
                )
                .order_by(desc(Forecast.generated_at), asc(Forecast.step_index))
                .limit(1)
            )
        ).scalar_one_or_none()

        forecast_direction: str | None = None
        if latest_fc is not None:
            pred = float(latest_fc.predicted_value)
            last_close = float(last_candle.close)
            if pred > last_close * 1.001:
                forecast_direction = "UPWARD"
            elif pred < last_close * 0.999:
                forecast_direction = "DOWNWARD"
            else:
                forecast_direction = "FLAT"

        results: list[StrategyEvaluationResult] = []
        now = datetime.now(UTC)

        for defn in definitions:
            if not defn.enabled:
                continue
            impl = STRATEGY_REGISTRY.get(defn.code)
            if impl is None:
                continue
            ctx = StrategyContext(
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                timeframe=timeframe,
                candles_with_indicators=ind_df,
                data_cutoff=last_candle.candle_time,
                latest_is_complete=last_candle.is_complete,
                forecast_direction=forecast_direction,
                parameters=defn.parameters or {},
            )
            res = impl.evaluate(ctx)
            results.append(res)

            if persist:
                session.add(
                    StrategySignal(
                        instrument_id=instrument.id,
                        strategy_id=defn.id,
                        forecast_id=latest_fc.id if latest_fc else None,
                        timeframe=timeframe,
                        signal=res.signal,
                        trend=res.trend,
                        risk_level=res.risk_level,
                        reasons=res.reasons,
                        indicator_snapshot=res.indicator_snapshot,
                        forecast_direction=res.forecast_direction,
                        generated_at=now,
                        data_cutoff=res.data_cutoff,
                        strategy_version=res.strategy_version,
                    )
                )

        if persist:
            await session.commit()
        return results
