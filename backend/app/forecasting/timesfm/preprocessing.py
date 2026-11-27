from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from app.core.exceptions import ValidationDomainError

MIN_CONTEXT_POINTS = 32
MAX_MISSING_RATIO = 0.2


@dataclass(frozen=True)
class PreparedSeries:
    symbol: str
    timeframe: str
    values: np.ndarray
    timestamps: list[datetime]
    input_cutoff: datetime
    last_close: float


def prepare_close_series(
    symbol: str,
    timeframe: str,
    candles_df: pd.DataFrame,
    max_context: int,
    cutoff_time: datetime | None = None,
) -> PreparedSeries:
    """Validate and prepare a univariate close price series without future leakage."""
    if timeframe not in {"1d", "15m"}:
        raise ValidationDomainError(f"Unsupported timeframe '{timeframe}'.")

    if candles_df.empty:
        raise ValidationDomainError(f"No candle data available for {symbol} ({timeframe}).")

    df = candles_df.sort_values("candle_time").copy()
    if cutoff_time is not None:
        df = df[df["candle_time"] <= cutoff_time]

    if "is_complete" in df.columns:
        df = df[df["is_complete"].astype(bool)]

    if len(df) < MIN_CONTEXT_POINTS:
        raise ValidationDomainError(
            f"Insufficient context for {symbol} ({timeframe}): need >= {MIN_CONTEXT_POINTS}, "
            f"got {len(df)}."
        )

    df = df.iloc[-max_context:]
    raw_closes = pd.to_numeric(df["close"], errors="coerce").to_numpy(dtype=np.float32)

    nan_ratio = float(np.isnan(raw_closes).sum()) / float(len(raw_closes))
    if nan_ratio > MAX_MISSING_RATIO:
        raise ValidationDomainError(
            f"Input series for {symbol} has excessive missing values ({nan_ratio:.1%})."
        )

    if np.any(raw_closes <= 0):
        raise ValidationDomainError(f"Input close prices for {symbol} must be strictly positive.")

    timestamps = list(df["candle_time"])
    input_cutoff = timestamps[-1]
    last_close = float(raw_closes[-1])

    return PreparedSeries(
        symbol=symbol,
        timeframe=timeframe,
        values=raw_closes,
        timestamps=timestamps,
        input_cutoff=input_cutoff,
        last_close=last_close,
    )
