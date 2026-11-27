from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.redis import get_redis_client
from app.models import Alert, Instrument, StrategyDefinition, StrategySignal
from app.notifications.services.sms_service import SMSDeliveryService
from app.notifications.templates.alert_templates import format_signal_sms


class AlertService:
    """Creates alerts only for actionable, materially changed signals respecting cooldowns."""

    def __init__(
        self,
        sms_service: SMSDeliveryService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.sms_service = sms_service or SMSDeliveryService(settings=self.settings)

    async def process_signal_for_alert(
        self,
        session: AsyncSession,
        signal_row: StrategySignal,
        instrument: Instrument,
        strategy: StrategyDefinition,
        sms_enabled_override: bool | None = None,
    ) -> Alert | None:
        if signal_row.signal not in {"BULLISH_SETUP", "BEARISH_SETUP"}:
            return None

        # Material-change deduplication: skip if previous signal for same key was identical
        prev_stmt = (
            select(StrategySignal)
            .where(
                and_(
                    StrategySignal.instrument_id == instrument.id,
                    StrategySignal.strategy_id == strategy.id,
                    StrategySignal.timeframe == signal_row.timeframe,
                    StrategySignal.id < signal_row.id,
                )
            )
            .order_by(desc(StrategySignal.id))
            .limit(1)
        )
        prev_sig = (await session.execute(prev_stmt)).scalar_one_or_none()
        if prev_sig is not None and prev_sig.signal == signal_row.signal:
            return None

        # Cooldown check (Redis primary, DB fallback)
        cooldown_key = f"alert_cooldown:{instrument.symbol}:{strategy.code}:{signal_row.timeframe}"
        cooldown_seconds = max(60, self.settings.sms_cooldown_minutes * 60)
        try:
            redis = get_redis_client()
            acquired = await redis.set(
                cooldown_key, signal_row.signal, ex=cooldown_seconds, nx=True
            )
            if not acquired:
                return None
        except Exception:
            cutoff = datetime.now(UTC) - timedelta(minutes=self.settings.sms_cooldown_minutes)
            recent_alert = (
                await session.execute(
                    select(Alert)
                    .where(
                        and_(
                            Alert.instrument_id == instrument.id,
                            Alert.strategy_id == strategy.id,
                            Alert.created_at >= cutoff,
                        )
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if recent_alert is not None:
                return None

        rsi_val = (signal_row.indicator_snapshot or {}).get("rsi_14")
        body, variables = format_signal_sms(
            symbol=instrument.symbol,
            signal=signal_row.signal,
            timeframe=signal_row.timeframe,
            rsi=float(rsi_val) if rsi_val is not None else None,
            trend=signal_row.trend,
            forecast_direction=signal_row.forecast_direction,
        )

        alert = Alert(
            signal_id=signal_row.id,
            instrument_id=instrument.id,
            strategy_id=strategy.id,
            alert_type=signal_row.signal,
            message=body,
            status="pending",
        )
        session.add(alert)
        await session.commit()
        await session.refresh(alert)

        await self.sms_service.dispatch_alert(
            session=session,
            alert=alert,
            variables=variables,
            sms_enabled_override=sms_enabled_override,
        )
        return alert
