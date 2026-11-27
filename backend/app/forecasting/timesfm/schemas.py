from datetime import datetime

from pydantic import BaseModel, Field


class ForecastRunRequest(BaseModel):
    timeframe: str = Field(default="1d", pattern="^(1d|15m)$")
    horizon: int | None = Field(default=None, ge=1, le=30)
    run_evaluation: bool = True


class ForecastPointOut(BaseModel):
    step_index: int
    forecast_for: datetime
    predicted_value: float
    lower_quantile: float | None = None
    upper_quantile: float | None = None
    quantiles: dict[str, float] | None = None


class BaselineMetricOut(BaseModel):
    mae: float
    rmse: float
    directional_accuracy: float


class ForecastEvaluationOut(BaseModel):
    mae: float | None = None
    rmse: float | None = None
    mape: float | None = None
    directional_accuracy: float | None = None
    quantile_coverage_80: float | None = None
    baselines: dict[str, BaselineMetricOut] = Field(default_factory=dict)


class ForecastBundleOut(BaseModel):
    symbol: str
    timeframe: str
    model_name: str
    model_version: str
    checkpoint: str
    device: str
    generated_at: datetime
    input_cutoff: datetime
    horizon: int
    is_experimental: bool = True
    disclaimer: str = (
        "Experimental TimesFM 2.5 statistical research output. "
        "Not a guaranteed prediction or financial advice."
    )
    points: list[ForecastPointOut]
    evaluation: ForecastEvaluationOut | None = None


class ForecastJobQueuedOut(BaseModel):
    job_id: str
    model_run_id: int | None = None
    symbol: str
    timeframe: str
    horizon: int
    status: str
