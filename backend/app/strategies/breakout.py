import pandas as pd

from app.strategies.base import (
    SignalType,
    StrategyContext,
    StrategyEvaluationResult,
    TradingStrategy,
    TrendType,
)
from app.strategies.risk_rules import (
    check_data_freshness_and_completeness,
    classify_volatility_risk,
)


def _sf(val: object) -> float | None:
    if val is None or pd.isna(val):
        return None
    return round(float(val), 4)


class VolumeBreakoutStrategy(TradingStrategy):
    code = "volume_breakout"
    name = "Volume Breakout (Range + ATR)"
    description = (
        "Identifies price breakouts above/below the prior N-bar range confirmed by "
        "volume expansion and ATR volatility bounds."
    )
    version = "1.0.0"
    default_parameters = {
        "lookback_bars": 20,
        "volume_expansion_ratio": 1.35,
        "min_candles": 30,
    }

    def evaluate(self, ctx: StrategyContext) -> StrategyEvaluationResult:
        params = {**self.default_parameters, **ctx.parameters}
        lookback = int(params["lookback_bars"])
        vol_ratio = float(params["volume_expansion_ratio"])
        ok, err_sig, err_reason = check_data_freshness_and_completeness(
            ctx, min_candles=max(lookback + 2, int(params["min_candles"]))
        )
        df = ctx.candles_with_indicators
        latest = df.iloc[-1] if len(df) > 0 else None

        snapshot = {
            "close": _sf(latest["close"]) if latest is not None else None,
            "volume": _sf(latest["volume"]) if latest is not None else None,
            "volume_sma_20": _sf(latest.get("volume_sma_20")) if latest is not None else None,
            "atr_14": _sf(latest.get("atr_14")) if latest is not None else None,
        }

        if not ok:
            return StrategyEvaluationResult(
                strategy_code=self.code,
                strategy_version=self.version,
                signal=err_sig or "INSUFFICIENT_DATA",  # type: ignore[arg-type]
                trend="UNKNOWN",
                risk_level="BLOCKED",
                reasons=[err_reason or "Data validation failed."],
                indicator_snapshot=snapshot,
                forecast_direction=ctx.forecast_direction,
                data_cutoff=ctx.data_cutoff,
            )

        prior_window = df.iloc[-(lookback + 1) : -1]
        prior_high = float(prior_window["high"].max())
        prior_low = float(prior_window["low"].min())
        close = float(latest["close"])
        vol = float(latest["volume"])
        vol_sma = snapshot["volume_sma_20"]
        atr14 = snapshot["atr_14"]
        snapshot["prior_range_high"] = round(prior_high, 4)
        snapshot["prior_range_low"] = round(prior_low, 4)

        vol_expanded = True if not vol_sma or vol_sma <= 0 else (vol >= vol_sma * vol_ratio)

        reasons: list[str] = []
        signal: SignalType = "NEUTRAL"
        trend: TrendType = "SIDEWAYS"

        if close > prior_high:
            trend = "BULLISH"
            reasons.append(
                f"Close ({close:.2f}) broke above prior {lookback}-bar high ({prior_high:.2f})."
            )
            if vol_expanded:
                signal = "BULLISH_SETUP"
                reasons.append(f"Volume expanded >= {vol_ratio:.2f}x 20-period SMA.")
            else:
                reasons.append("Breakout lacks volume expansion confirmation.")
        elif close < prior_low:
            trend = "BEARISH"
            reasons.append(
                f"Close ({close:.2f}) broke below prior {lookback}-bar low ({prior_low:.2f})."
            )
            if vol_expanded:
                signal = "BEARISH_SETUP"
                reasons.append(f"Volume expanded >= {vol_ratio:.2f}x 20-period SMA.")
            else:
                reasons.append("Breakdown lacks volume expansion confirmation.")
        else:
            reasons.append(
                f"Price ({close:.2f}) remains inside {lookback}-bar range "
                f"[{prior_low:.2f}, {prior_high:.2f}]."
            )

        return StrategyEvaluationResult(
            strategy_code=self.code,
            strategy_version=self.version,
            signal=signal,
            trend=trend,
            risk_level=classify_volatility_risk(close, atr14),
            reasons=reasons,
            indicator_snapshot=snapshot,
            forecast_direction=ctx.forecast_direction,
            data_cutoff=ctx.data_cutoff,
        )
