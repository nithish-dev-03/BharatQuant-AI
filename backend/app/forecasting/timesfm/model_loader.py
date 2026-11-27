import logging
import time
from dataclasses import dataclass
from threading import Lock
from typing import Protocol

import numpy as np

from app.core.config import Settings, get_settings
from app.forecasting.timesfm.config import (
    TIMESFM_CHECKPOINT,
    TimesFMProfileConfig,
    get_profile_config,
)

logger = logging.getLogger(__name__)


class ForecasterBackend(Protocol):
    device_name: str
    is_real_timesfm: bool

    def forecast(self, horizon: int, inputs: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]: ...


@dataclass
class LightweightExperimentalFallback:
    """Deterministic lightweight fallback used ONLY when TIMESFM_LOAD_REAL_WEIGHTS=false."""

    device_name: str = "cpu-fallback"
    is_real_timesfm: bool = False

    def forecast(self, horizon: int, inputs: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        batch_points: list[np.ndarray] = []
        batch_quantiles: list[np.ndarray] = []

        for arr in inputs:
            series = np.asarray(arr, dtype=np.float32)
            window = series[-min(len(series), 20) :]
            diffs = np.diff(window) if len(window) > 1 else np.array([0.0], dtype=np.float32)
            drift = float(np.mean(diffs)) * 0.35
            vol = float(np.std(diffs)) if len(diffs) > 1 else float(series[-1]) * 0.005
            vol = max(vol, float(series[-1]) * 0.002)

            steps = np.arange(1, horizon + 1, dtype=np.float32)
            median = series[-1] + drift * steps
            z_scores = np.array(
                [0.0, -1.2816, -0.8416, -0.5244, -0.2533, 0.0, 0.2533, 0.5244, 0.8416, 1.2816],
                dtype=np.float32,
            )
            scale = vol * np.sqrt(steps)[:, None]
            quantiles = median[:, None] + scale * z_scores[None, :]
            quantiles[:, 0] = median  # index 0 = mean, 1 = q10 .. 9 = q90
            batch_points.append(median)
            batch_quantiles.append(quantiles)

        return np.stack(batch_points, axis=0), np.stack(batch_quantiles, axis=0)


class TimesFMModelManager:
    """Singleton-style loader for TimesFM 2.5 PyTorch with configurable device & CPU fallback."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._compiled_models: dict[str, ForecasterBackend] = {}
        self._raw_model = None
        self._resolved_device: str = "cpu"

    def _select_device(self, requested: str) -> str:
        try:
            import torch

            if requested == "cpu":
                return "cpu"
            if requested == "cuda":
                if torch.cuda.is_available():
                    return "cuda:0"
                logger.warning(
                    "TIMESFM_DEVICE=cuda requested, but CUDA is unavailable; falling back to CPU."
                )
                return "cpu"
            # auto
            return "cuda:0" if torch.cuda.is_available() else "cpu"
        except ImportError:
            return "cpu"

    def get_forecaster(self, timeframe: str, settings: Settings | None = None) -> ForecasterBackend:
        cfg = settings or get_settings()
        profile = get_profile_config(timeframe, cfg)

        with self._lock:
            if timeframe in self._compiled_models:
                return self._compiled_models[timeframe]

            if not cfg.timesfm_load_real_weights:
                backend = LightweightExperimentalFallback()
                self._compiled_models[timeframe] = backend
                return backend

            backend = self._load_and_compile_real_timesfm(profile, cfg)
            self._compiled_models[timeframe] = backend
            return backend

    def _load_and_compile_real_timesfm(
        self, profile: TimesFMProfileConfig, cfg: Settings
    ) -> ForecasterBackend:
        import timesfm
        import torch

        target_device = self._select_device(cfg.timesfm_device)
        start_ts = time.perf_counter()

        if target_device.startswith("cuda"):
            torch.set_float32_matmul_precision("high")

        try:
            model = self._ensure_loaded(timesfm, torch, target_device, cfg.timesfm_model_id)
            self._compile_model(timesfm, model, profile)
            elapsed = time.perf_counter() - start_ts
            logger.info(
                "TimesFM 2.5 ready for timeframe=%s on device=%s in %.2fs",
                profile.timeframe,
                target_device,
                elapsed,
            )
            return _RealTimesFMAdapter(model=model, device_name=target_device)
        except RuntimeError as exc:
            if target_device.startswith("cuda") and "out of memory" in str(exc).lower():
                logger.warning("CUDA OOM while loading/compiling TimesFM 2.5; falling back to CPU.")
                torch.cuda.empty_cache()
                self._raw_model = None
                model = self._ensure_loaded(timesfm, torch, "cpu", cfg.timesfm_model_id)
                self._compile_model(timesfm, model, profile)
                return _RealTimesFMAdapter(model=model, device_name="cpu")
            raise

    def _ensure_loaded(self, timesfm_mod, torch_mod, device: str, model_id: str):
        if self._raw_model is None:
            model = timesfm_mod.TimesFM_2p5_200M_torch.from_pretrained(
                model_id or TIMESFM_CHECKPOINT
            )
            model.model.device = torch_mod.device(device)
            model.model.to(model.model.device)
            model.model.eval()
            self._raw_model = model
            self._resolved_device = device
        return self._raw_model

    def _compile_model(self, timesfm_mod, model, profile: TimesFMProfileConfig) -> None:
        fc = timesfm_mod.ForecastConfig(
            max_context=profile.max_context,
            max_horizon=profile.max_horizon,
            normalize_inputs=profile.normalize_inputs,
            per_core_batch_size=profile.per_core_batch_size,
            use_continuous_quantile_head=profile.use_continuous_quantile_head,
            force_flip_invariance=profile.force_flip_invariance,
            infer_is_positive=profile.infer_is_positive,
            fix_quantile_crossing=profile.fix_quantile_crossing,
            return_backcast=profile.return_backcast,
        )
        model.compile(fc)


@dataclass
class _RealTimesFMAdapter:
    model: object
    device_name: str
    is_real_timesfm: bool = True

    def forecast(self, horizon: int, inputs: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        return self.model.forecast(horizon=horizon, inputs=inputs)  # type: ignore[attr-defined]


_manager = TimesFMModelManager()


def get_model_manager() -> TimesFMModelManager:
    return _manager
