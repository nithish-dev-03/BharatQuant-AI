import pandas as pd


def compute_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """Compute Wilder's Average True Range (ATR)."""
    if period <= 0:
        raise ValueError("ATR period must be positive")
    high_s = high.astype(float)
    low_s = low.astype(float)
    c_prev = close.astype(float).shift(1)

    tr = pd.concat(
        [
            high_s - low_s,
            (high_s - c_prev).abs(),
            (low_s - c_prev).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
