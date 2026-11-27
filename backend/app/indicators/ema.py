import pandas as pd


def compute_ema(series: pd.Series, period: int) -> pd.Series:
    """Compute Exponential Moving Average with standard min_periods=period."""
    if period <= 0:
        raise ValueError("EMA period must be positive")
    return series.astype(float).ewm(span=period, adjust=False, min_periods=period).mean()
