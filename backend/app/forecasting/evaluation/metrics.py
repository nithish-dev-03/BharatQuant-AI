import numpy as np

from app.forecasting.evaluation.baselines import (
    drift_baseline,
    moving_average_baseline,
    persistence_baseline,
)
from app.forecasting.timesfm.model_loader import ForecasterBackend
from app.forecasting.timesfm.schemas import BaselineMetricOut, ForecastEvaluationOut


def compute_mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted)))


def compute_rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def compute_mape(actual: np.ndarray, predicted: np.ndarray) -> float | None:
    nonzero = actual != 0
    if not np.any(nonzero):
        return None
    return float(np.mean(np.abs((actual[nonzero] - predicted[nonzero]) / actual[nonzero])) * 100.0)


def compute_directional_accuracy(
    last_observed: float, actual: np.ndarray, predicted: np.ndarray
) -> float:
    actual_dir = np.sign(actual - last_observed)
    pred_dir = np.sign(predicted - last_observed)
    return float(np.mean(actual_dir == pred_dir) * 100.0)


def walk_forward_evaluate(
    values: np.ndarray,
    backend: ForecasterBackend,
    horizon: int,
    min_train_len: int = 40,
    max_origins: int = 6,
) -> ForecastEvaluationOut:
    """Chronological rolling-origin evaluation strictly preventing future leakage."""
    n = len(values)
    if n < min_train_len + horizon:
        return ForecastEvaluationOut()

    origins = list(
        range(min_train_len, n - horizon + 1, max(1, (n - horizon - min_train_len) // max_origins))
    )
    origins = origins[-max_origins:]

    all_actual: list[np.ndarray] = []
    all_pred: list[np.ndarray] = []
    dir_hits: list[float] = []
    cov_hits: list[float] = []

    base_preds: dict[str, list[np.ndarray]] = {
        "persistence": [],
        "moving_average": [],
        "drift": [],
    }
    base_dirs: dict[str, list[float]] = {
        "persistence": [],
        "moving_average": [],
        "drift": [],
    }

    for cutoff_idx in origins:
        train = values[:cutoff_idx].astype(np.float32)
        actual = values[cutoff_idx : cutoff_idx + horizon].astype(float)
        anchor = float(train[-1])

        point_fc, quant_fc = backend.forecast(horizon=horizon, inputs=[train])
        pred = point_fc[0].astype(float)
        q10 = quant_fc[0, :, 1].astype(float)
        q90 = quant_fc[0, :, 9].astype(float)

        all_actual.append(actual)
        all_pred.append(pred)
        dir_hits.append(compute_directional_accuracy(anchor, actual, pred))
        cov_hits.append(float(np.mean((actual >= q10) & (actual <= q90)) * 100.0))

        for name, fn in (
            ("persistence", persistence_baseline),
            ("moving_average", moving_average_baseline),
            ("drift", drift_baseline),
        ):
            b_pred = fn(train, horizon)
            base_preds[name].append(b_pred)
            base_dirs[name].append(compute_directional_accuracy(anchor, actual, b_pred))

    actual_flat = np.concatenate(all_actual)
    pred_flat = np.concatenate(all_pred)
    mape_val = compute_mape(actual_flat, pred_flat)

    baselines_out = {
        name: BaselineMetricOut(
            mae=round(compute_mae(actual_flat, np.concatenate(preds)), 4),
            rmse=round(compute_rmse(actual_flat, np.concatenate(preds)), 4),
            directional_accuracy=round(float(np.mean(base_dirs[name])), 2),
        )
        for name, preds in base_preds.items()
    }

    return ForecastEvaluationOut(
        mae=round(compute_mae(actual_flat, pred_flat), 4),
        rmse=round(compute_rmse(actual_flat, pred_flat), 4),
        mape=round(mape_val, 3) if mape_val is not None else None,
        directional_accuracy=round(float(np.mean(dir_hits)), 2),
        quantile_coverage_80=round(float(np.mean(cov_hits)), 2),
        baselines=baselines_out,
    )
