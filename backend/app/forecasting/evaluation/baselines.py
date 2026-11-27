import numpy as np


def persistence_baseline(history: np.ndarray, horizon: int) -> np.ndarray:
    """Last-value persistence baseline."""
    return np.full(horizon, float(history[-1]), dtype=float)


def moving_average_baseline(history: np.ndarray, horizon: int, window: int = 5) -> np.ndarray:
    """Simple trailing moving average baseline."""
    val = float(np.mean(history[-min(len(history), window) :]))
    return np.full(horizon, val, dtype=float)


def drift_baseline(history: np.ndarray, horizon: int) -> np.ndarray:
    """Linear drift baseline from first to last value in context window."""
    if len(history) < 2:
        return persistence_baseline(history, horizon)
    slope = (float(history[-1]) - float(history[0])) / float(len(history) - 1)
    steps = np.arange(1, horizon + 1, dtype=float)
    return float(history[-1]) + slope * steps
