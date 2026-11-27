import pandas as pd


def compute_volume_sma(volume: pd.Series, period: int = 20) -> pd.Series:
    """Compute Simple Moving Average of traded volume."""
    if period <= 0:
        raise ValueError("Volume SMA period must be positive")
    return volume.astype(float).rolling(window=period, min_periods=period).mean()
