# ADR-003: Google TimesFM 2.5 Integration & Hardware Fallback Policy

## Status
Accepted

## Context
Google Research released TimesFM 2.5 (`google/timesfm-2.5-200m-pytorch`, Apache-2.0 weights) and later TimesFM 3.0 (`timesfm-non-commercial-license-v1.0` for self-hosted weights). The project requires TimesFM 2.5 (`timesfm.TimesFM_2p5_200M_torch`) for V1, running on workstations with 16 GB RAM and optional 8 GB VRAM GPUs (e.g., RTX 4060) or CPU-only environments.

## Decision
1. Pin V1 to **TimesFM 2.5** (`google/timesfm-2.5-200m-pytorch`, class `timesfm.TimesFM_2p5_200M_torch`). Document TimesFM 3.0 only as a future upgrade note.
2. Isolate TimesFM inside `app/forecasting/timesfm/` and initialize it once inside the ARQ worker (`model_loader.py`), never inside FastAPI HTTP handlers.
3. Implement configurable device selection (`TIMESFM_DEVICE=auto|cuda|cpu`) with automatic fallback to CPU if CUDA is unavailable or encounters OOM during initialization/compilation.
4. Keep Daily (horizons 1, 3, 5) and 15-minute Intraday (horizons 1, 2, 4) configurations, preprocessing, and walk-forward evaluations strictly separate.
5. Quantile outputs (`point_forecast` shape `(B, H)`, `quantile_forecast` shape `(B, H, 10)` where index 1 is q10 and index 9 is q90) are stored as experimental prediction intervals—never converted into fabricated confidence percentages.

## Consequences
- Safe execution within 8 GB VRAM / 16 GB RAM limits using configurable `per_core_batch_size` and `max_context`.
- Unit and integration tests can run with a deterministic fake forecaster or real CPU inference without requiring GPU hardware in CI.
