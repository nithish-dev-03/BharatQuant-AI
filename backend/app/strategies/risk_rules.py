from datetime import UTC, datetime, timedelta

from app.market_data.calendar import is_trading_day, to_ist
from app.strategies.base import RiskLevelType, StrategyContext


def check_data_freshness_and_completeness(
    ctx: StrategyContext,
    min_candles: int = 55,
    max_stale_days: int = 5,
    max_stale_intraday_hours: int = 72,
    reference_now: datetime | None = None,
) -> tuple[bool, str | None, str | None]:
    """Validate sufficient history, candle completion, and data freshness."""
    df = ctx.candles_with_indicators
    if len(df) < min_candles:
        return (
            False,
            "INSUFFICIENT_DATA",
            f"Requires at least {min_candles} candles; found {len(df)}.",
        )

    if not ctx.latest_is_complete:
        return (
            False,
            "STALE_DATA",
            "Latest candle is incomplete; blocked by risk validation.",
        )

    now = reference_now or datetime.now(UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    cutoff = ctx.data_cutoff
    if cutoff.tzinfo is None:
        cutoff = cutoff.replace(tzinfo=UTC)

    age = now - cutoff
    # Account for weekends/holidays by allowing multi-day gaps when non-trading days occur
    if ctx.timeframe == "1d":
        if age > timedelta(days=max_stale_days):
            ist_now = to_ist(now).date()
            recent_trading = sum(
                1
                for offset in range(1, max_stale_days + 1)
                if is_trading_day(ist_now - timedelta(days=offset))
            )
            if recent_trading >= 2:
                return (
                    False,
                    "STALE_DATA",
                    f"Daily candle cutoff ({cutoff.date()}) is stale by {age.days} days.",
                )
    else:
        if age > timedelta(hours=max_stale_intraday_hours):
            return (
                False,
                "STALE_DATA",
                f"15m intraday cutoff ({cutoff.isoformat()}) is stale.",
            )

    return True, None, None


def classify_volatility_risk(close: float, atr_14: float | None) -> RiskLevelType:
    if atr_14 is None or close <= 0:
        return "MODERATE"
    atr_pct = (atr_14 / close) * 100.0
    if atr_pct >= 3.0:
        return "HIGH"
    if atr_pct >= 1.2:
        return "MODERATE"
    return "LOW"
