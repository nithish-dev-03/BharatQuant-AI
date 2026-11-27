from dataclasses import dataclass

from app.core.config import Settings, get_settings

TIMESFM_MODEL_VERSION = "2.5"
TIMESFM_CHECKPOINT = "google/timesfm-2.5-200m-pytorch"

# Quantile tensor indices verified in google-research/timesfm src/timesfm/configs.py:
# index 0 = point head mean, indices 1..9 = deciles 0.1..0.9 (index 5 = median 0.5)
QUANTILE_IDX_Q10 = 1
QUANTILE_IDX_Q50 = 5
QUANTILE_IDX_Q90 = 9

SUPPORTED_DAILY_HORIZONS = (1, 3, 5)
SUPPORTED_INTRADAY_HORIZONS = (1, 2, 4)


@dataclass(frozen=True)
class TimesFMProfileConfig:
    timeframe: str
    max_context: int
    max_horizon: int
    supported_horizons: tuple[int, ...]
    per_core_batch_size: int
    normalize_inputs: bool = True
    use_continuous_quantile_head: bool = True
    force_flip_invariance: bool = True
    infer_is_positive: bool = True
    fix_quantile_crossing: bool = True
    return_backcast: bool = False


def get_profile_config(timeframe: str, settings: Settings | None = None) -> TimesFMProfileConfig:
    """Return strictly separated daily or 15-minute TimesFM 2.5 configuration."""
    cfg = settings or get_settings()
    if timeframe == "1d":
        return TimesFMProfileConfig(
            timeframe="1d",
            max_context=max(32, cfg.timesfm_daily_max_context),
            max_horizon=max(128, cfg.timesfm_daily_max_horizon),
            supported_horizons=SUPPORTED_DAILY_HORIZONS,
            per_core_batch_size=cfg.timesfm_batch_size,
        )
    if timeframe == "15m":
        return TimesFMProfileConfig(
            timeframe="15m",
            max_context=max(32, cfg.timesfm_intraday_max_context),
            max_horizon=max(128, cfg.timesfm_intraday_max_horizon),
            supported_horizons=SUPPORTED_INTRADAY_HORIZONS,
            per_core_batch_size=cfg.timesfm_batch_size,
        )
    raise ValueError(f"Unsupported forecasting timeframe: {timeframe}")
