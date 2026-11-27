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


class MomentumStrategy(TradingStrategy):
    code = "momentum"
    name = "Momentum (RSI + MACD + Volume)"
    description = (
        "Combines RSI 14 momentum zone, MACD histogram expansion, EMA 20 price trend, "
        "and volume relative to 20-period average."
    )
    version = "1.0.0"
    default_parameters = {
        "rsi_bull_min": 55.0,
        "rsi_bull_max": 75.0,
        "rsi_bear_min": 25.0,
        "rsi_bear_max": 45.0,
        "volume_multiplier": 1.0,
        "min_candles": 40,
    }

    def evaluate(self, ctx: StrategyContext) -> StrategyEvaluationResult:
        params = {**self.default_parameters, **ctx.parameters}
        ok, err_sig, err_reason = check_data_freshness_and_completeness(
            ctx, min_candles=int(params["min_candles"])
        )
        df = ctx.candles_with_indicators
        latest = df.iloc[-1] if len(df) > 0 else None

        snapshot = {
            "close": _sf(latest["close"]) if latest is not None else None,
            "ema_20": _sf(latest.get("ema_20")) if latest is not None else None,
            "rsi_14": _sf(latest.get("rsi_14")) if latest is not None else None,
            "macd_hist": _sf(latest.get("macd_hist")) if latest is not None else None,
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

        close = snapshot["close"]
        ema20 = snapshot["ema_20"]
        rsi = snapshot["rsi_14"]
        hist = snapshot["macd_hist"]
        vol = snapshot["volume"] or 0.0
        vol_sma = snapshot["volume_sma_20"]
        atr14 = snapshot["atr_14"]

        if None in (close, ema20, rsi, hist):
            return StrategyEvaluationResult(
                strategy_code=self.code,
                strategy_version=self.version,
                signal="INSUFFICIENT_DATA",
                trend="UNKNOWN",
                risk_level="BLOCKED",
                reasons=["Momentum indicators require more historical bars."],
                indicator_snapshot=snapshot,
                forecast_direction=ctx.forecast_direction,
                data_cutoff=ctx.data_cutoff,
            )

        assert close is not None and ema20 is not None and rsi is not None and hist is not None
        vol_ok = True
        if vol_sma and vol_sma > 0:
            vol_ok = vol >= vol_sma * float(params["volume_multiplier"])

        reasons: list[str] = []
        trend: TrendType = (
            "BULLISH" if close > ema20 else ("BEARISH" if close < ema20 else "SIDEWAYS")
        )
        signal: SignalType = "NEUTRAL"

        if (
            float(params["rsi_bull_min"]) <= rsi <= float(params["rsi_bull_max"])
            and hist > 0
            and close > ema20
        ):
            reasons.append(
                f"RSI 14 ({rsi:.1f}) is in bullish momentum zone with positive "
                f"MACD histogram ({hist:.2f})."
            )
            if vol_ok:
                signal = "BULLISH_SETUP"
                reasons.append("Volume meets confirmation threshold relative to 20-period SMA.")
            else:
                reasons.append("Volume is below confirmation threshold; setup kept neutral.")
        elif (
            float(params["rsi_bear_min"]) <= rsi <= float(params["rsi_bear_max"])
            and hist < 0
            and close < ema20
        ):
            reasons.append(
                f"RSI 14 ({rsi:.1f}) shows bearish momentum with negative "
                f"MACD histogram ({hist:.2f})."
            )
            if vol_ok:
                signal = "BEARISH_SETUP"
                reasons.append("Downside volume meets confirmation threshold.")
            else:
                reasons.append("Volume is subdued; bearish momentum remains neutral.")
        else:
            reasons.append(
                f"RSI 14 ({rsi:.1f}) and MACD histogram ({hist:.2f}) "
                "show no actionable momentum setup."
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
