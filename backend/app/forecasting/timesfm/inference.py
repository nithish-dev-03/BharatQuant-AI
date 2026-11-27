import time
from dataclasses import dataclass

import numpy as np

from app.core.exceptions import ValidationDomainError
from app.forecasting.timesfm.config import (
    QUANTILE_IDX_Q10,
    QUANTILE_IDX_Q50,
    QUANTILE_IDX_Q90,
)
from app.forecasting.timesfm.model_loader import ForecasterBackend
from app.forecasting.timesfm.preprocessing import PreparedSeries


@dataclass(frozen=True)
class RawForecastResult:
    symbol: str
    timeframe: str
    horizon: int
    point_forecast: np.ndarray  # shape (horizon,)
    quantile_forecast: np.ndarray  # shape (horizon, 10)
    q10: np.ndarray
    q50: np.ndarray
    q90: np.ndarray
    latency_ms: float
    device: str
    is_real_timesfm: bool


def run_forecast_inference(
    backend: ForecasterBackend,
    series: PreparedSeries,
    horizon: int,
) -> RawForecastResult:
    """Execute zero-shot inference and validate output tensor shapes & finiteness."""
    start = time.perf_counter()
    point_fc, quant_fc = backend.forecast(horizon=horizon, inputs=[series.values])
    latency_ms = (time.perf_counter() - start) * 1000.0

    if point_fc.shape != (1, horizon):
        raise ValidationDomainError(
            f"Unexpected point_forecast shape {point_fc.shape}, expected (1, {horizon})."
        )
    if (
        quant_fc.ndim != 3
        or quant_fc.shape[0] != 1
        or quant_fc.shape[1] != horizon
        or quant_fc.shape[2] < 10
    ):
        raise ValidationDomainError(
            f"Unexpected quantile_forecast shape {quant_fc.shape}, expected (1, {horizon}, 10)."
        )
    if np.isnan(point_fc).any() or np.isnan(quant_fc).any():
        raise ValidationDomainError("TimesFM produced NaN values in forecast output.")

    pts = point_fc[0].astype(float)
    q_mat = quant_fc[0].astype(float)
    return RawForecastResult(
        symbol=series.symbol,
        timeframe=series.timeframe,
        horizon=horizon,
        point_forecast=pts,
        quantile_forecast=q_mat,
        q10=q_mat[:, QUANTILE_IDX_Q10],
        q50=q_mat[:, QUANTILE_IDX_Q50],
        q90=q_mat[:, QUANTILE_IDX_Q90],
        latency_ms=round(latency_ms, 2),
        device=backend.device_name,
        is_real_timesfm=backend.is_real_timesfm,
    )
