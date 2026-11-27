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


def _safe_float(val: object) -> float | None:
    if val is None or pd.isna(val):
        return None
    return round(float(val), 4)


class TrendFollowingStrategy(TradingStrategy):
    code = "trend_following"
    name = "Trend Following (EMA + MACD)"
    description = (
        "Evaluates EMA 20 vs EMA 50 crossover alignment, price position relative to EMA 20, "
        "MACD signal confirmation, and optional TimesFM directional agreement."
    )
    version = "1.0.0"
    default_parameters = {
        "require_macd_confirmation": True,
        "use_forecast_agreement": True,
        "min_candles": 55,
    }

    def evaluate(self, ctx: StrategyContext) -> StrategyEvaluationResult:
        params = {**self.default_parameters, **ctx.parameters}
        min_candles = int(params["min_candles"])
        ok, err_sig, err_reason = check_data_freshness_and_completeness(
            ctx, min_candles=min_candles
        )
        df = ctx.candles_with_indicators
        latest = df.iloc[-1] if len(df) > 0 else None

        snapshot = {
            "close": _safe_float(latest["close"]) if latest is not None else None,
            "ema_20": _safe_float(latest.get("ema_20")) if latest is not None else None,
            "ema_50": _safe_float(latest.get("ema_50")) if latest is not None else None,
            "macd": _safe_float(latest.get("macd")) if latest is not None else None,
            "macd_signal": _safe_float(latest.get("macd_signal")) if latest is not None else None,
            "atr_14": _safe_float(latest.get("atr_14")) if latest is not None else None,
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
        ema50 = snapshot["ema_50"]
        macd = snapshot["macd"]
        macd_sig = snapshot["macd_signal"]
        atr14 = snapshot["atr_14"]

        if None in (close, ema20, ema50, macd, macd_sig):
            return StrategyEvaluationResult(
                strategy_code=self.code,
                strategy_version=self.version,
                signal="INSUFFICIENT_DATA",
                trend="UNKNOWN",
                risk_level="BLOCKED",
                reasons=["Indicators not yet warmed up for EMA 50 or MACD."],
                indicator_snapshot=snapshot,
                forecast_direction=ctx.forecast_direction,
                data_cutoff=ctx.data_cutoff,
            )

        assert close is not None and ema20 is not None and ema50 is not None
        assert macd is not None and macd_sig is not None

        reasons: list[str] = []
        trend: TrendType = "SIDEWAYS"
        signal: SignalType = "NEUTRAL"
        require_macd = bool(params["require_macd_confirmation"])
        use_forecast = bool(params["use_forecast_agreement"])

        if ema20 > ema50 and close > ema20:
            trend = "BULLISH"
            reasons.append(
                f"EMA 20 ({ema20:.2f}) is above EMA 50 ({ema50:.2f}) and "
                f"price ({close:.2f}) holds above EMA 20."
            )
            macd_bull = macd > macd_sig
            if not require_macd or macd_bull:
                reasons.append(f"MACD ({macd:.2f}) is above Signal ({macd_sig:.2f}).")
                if use_forecast and ctx.forecast_direction == "DOWNWARD":
                    reasons.append(
                        "TimesFM forecast points downward; downgraded to NEUTRAL for caution."
                    )
                else:
                    signal = "BULLISH_SETUP"
                    if ctx.forecast_direction == "UPWARD":
                        reasons.append("Experimental TimesFM trajectory aligns upward.")
            else:
                reasons.append(
                    f"MACD ({macd:.2f}) has not crossed above Signal ({macd_sig:.2f}); "
                    "setup remains neutral."
                )
        elif ema20 < ema50 and close < ema20:
            trend = "BEARISH"
            reasons.append(
                f"EMA 20 ({ema20:.2f}) is below EMA 50 ({ema50:.2f}) and "
                f"price ({close:.2f}) trades below EMA 20."
            )
            macd_bear = macd < macd_sig
            if not require_macd or macd_bear:
                reasons.append(f"MACD ({macd:.2f}) is below Signal ({macd_sig:.2f}).")
                if use_forecast and ctx.forecast_direction == "UPWARD":
                    reasons.append(
                        "TimesFM forecast points upward; downgraded to NEUTRAL for caution."
                    )
                else:
                    signal = "BEARISH_SETUP"
                    if ctx.forecast_direction == "DOWNWARD":
                        reasons.append("Experimental TimesFM trajectory aligns downward.")
            else:
                reasons.append(
                    f"MACD ({macd:.2f}) remains above Signal ({macd_sig:.2f}); "
                    "bearish setup unconfirmed."
                )
        else:
            reasons.append(
                "Moving averages and price show mixed alignment; no directional trend setup."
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
