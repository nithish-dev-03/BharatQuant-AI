from sqlalchemy import desc, select

from app.core.database import get_session_factory
from app.indicators.service import recalculate_indicators_for_instrument
from app.models import Instrument, StrategySignal
from app.notifications.services.alert_service import AlertService
from app.strategies.engine import StrategyEngine


async def evaluate_strategies_job(_ctx: dict, timeframe: str = "1d") -> int:
    engine = StrategyEngine()
    alert_svc = AlertService()
    evaluated = 0

    async with get_session_factory()() as session:
        defns = {d.code: d for d in await engine.seed_default_strategies(session)}
        instruments = list(
            (await session.execute(select(Instrument).where(Instrument.is_active.is_(True))))
            .scalars()
            .all()
        )
        for inst in instruments:
            await recalculate_indicators_for_instrument(session, inst.id, timeframe)
            results = await engine.evaluate_instrument(
                session, inst, timeframe=timeframe, persist=True
            )
            evaluated += len(results)
            # Trigger alert check for latest signals
            for res in results:
                defn = defns.get(res.strategy_code)
                if defn is None:
                    continue
                sig_row = (
                    await session.execute(
                        select(StrategySignal)
                        .where(
                            StrategySignal.instrument_id == inst.id,
                            StrategySignal.strategy_id == defn.id,
                            StrategySignal.timeframe == timeframe,
                        )
                        .order_by(desc(StrategySignal.id))
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if sig_row is not None:
                    await alert_svc.process_signal_for_alert(session, sig_row, inst, defn)
    return evaluated
