# Project Status — Indian Market AI Trading Assistant (V1)

**Last Updated**: 2026-11-27
**Current Phase**: Phases 0–8 Complete (V1 Ready for Local Dev & External Credential Configuration)

## Completed Phases
- **Phase 0**: Repository inspection, Google Research `timesfm` verification, architecture docs, implementation plan, and ADRs (`ADR-001` through `ADR-004`).
- **Phase 1**: Backend (`FastAPI`, `SQLAlchemy 2.x`, `Alembic`, `Redis`, `ARQ`) & Frontend (`React 18`, `TypeScript strict`, `Vite`, `Ant Design`, `Tailwind CSS`, `Redux Toolkit`, `TanStack Query`) foundation + `docker-compose.yml`.
- **Phase 2**: `MarketDataProvider` interface, `MockMarketDataProvider`, `TrueDataProvider` adapter, NSE/BSE `Asia/Kolkata` trading calendar, validation, idempotent candle ingestion, and instrument/watchlist/market endpoints.
- **Phase 3**: Pure technical indicators (`EMA 20/50`, `RSI 14`, `MACD 12/26/9`, `ATR 14`, `Volume SMA 20`), Trend Following / Momentum / Volume Breakout strategies, risk rules, and signal endpoints.
- **Phase 4**: TimesFM 2.5 adapter (`app/forecasting/timesfm/`) aligned with `google/timesfm-2.5-200m-pytorch` (`TimesFM_2p5_200M_torch`), independent `1d` and `15m` configs, CPU/CUDA device selection with fallback, statistical baselines, and walk-forward evaluation.
- **Phase 5**: Chronological no-lookahead backtesting engine with transaction costs, slippage, position sizing, equity/drawdown curves, walk-forward splits, and backtesting endpoints.
- **Phase 6**: `SMSProvider` interface, `MockSMSProvider`, `MSG91SMSProvider` (v5 Flow API), DLT-compatible templates, Redis-backed cooldown & deduplication, ARQ background worker (`workers/main.py`), alerts & settings APIs.
- **Phase 7**: All 9 lazy-loaded frontend pages with TradingView Lightweight Charts, dark-first + light themes, Zod + React Hook Form validation, and error boundaries.
- **Phase 8**: Full backend/frontend lint, TypeScript check, Vitest, Pytest, Alembic migration, and live FastAPI + PostgreSQL + Redis smoke verification.

## Implemented Features
- Read-only NSE/BSE market intelligence dashboard (zero brokerage integration, zero order placement).
- Configurable watchlist (add/remove symbols from Instrument Master).
- Delayed-data semantics (`candle_time` vs `received_at`, `delay_seconds`, explicit UI labels).
- Experimental TimesFM 2.5 forecasting pipeline + persistence/MA/drift baselines.
- Rule-based strategy evaluations with plain-English reasons and stale/incomplete data risk blocks.
- Historical strategy backtesting with equity curves and trade logs.
- SMS alert audit trail & settings with masked phone numbers and secret redaction.

## Pending Features (External Credentials / Optional Hardware)
- **TrueData Live Delayed Feed**: Supply `TRUEDATA_USERNAME` & `TRUEDATA_PASSWORD` and verify exact REST endpoint parameters against your subscription.
- **MSG91 Live SMS**: Complete TRAI DLT registration, create Flow template, and set `SMS_ENABLED=true`, `SMS_PROVIDER=msg91`, `MSG91_AUTH_KEY`, `MSG91_SENDER_ID`, `MSG91_DLT_TEMPLATE_ID`, `SMS_RECIPIENT`.
- **Real TimesFM 2.5 PyTorch Weights**: Install `uv sync --extra ml` and set `TIMESFM_LOAD_REAL_WEIGHTS=true` to download `google/timesfm-2.5-200m-pytorch` (~800 MB) and benchmark on workstation GPU/CPU.

## Known Issues
- Current container/host environment has no CUDA GPU (`nvidia-smi` unavailable), so `TIMESFM_DEVICE=auto` resolves to CPU; RTX 4060 CUDA benchmarking must be run on the target workstation with NVIDIA drivers installed.
- Host PostgreSQL already uses port `5432`, so Docker Compose maps PostgreSQL to `127.0.0.1:5433`.

## Commands to Run the Project
- Start DB & Redis: `docker compose up -d postgres redis`
- Run Migrations: `cd backend && uv run alembic upgrade head`
- Run Backend API: `cd backend && uv run uvicorn app.main:app --reload --port 8000`
- Run ARQ Worker: `cd backend && uv run arq workers.main.WorkerSettings`
- Run Frontend: `cd frontend && npm run dev`
- Run Backend Checks: `cd backend && uv run ruff check . && uv run pytest -v`
- Run Frontend Checks: `cd frontend && npm run lint && npm run test && npm run build`

## Latest Test Results
- **Backend Ruff Format & Lint**: Passed (`uv run ruff format --check . && uv run ruff check .` — 81 files formatted, 0 errors).
- **Backend Pytest**: 23/23 passed (`uv run pytest -v` in 1.26s).
- **Alembic Migration**: `uv run alembic upgrade head` applied `20261127_0001` cleanly to PostgreSQL 16.
- **Live API + PostgreSQL 16 + Redis 7 Smoke Test**: `/api/v1/health/ready` (`200 ready`), `/watchlists` (`200`), `/market/NIFTY%2050/candles` (`200`), `/signals/evaluate` (`200`), `/forecasts/NIFTY%2050/run` (`202 queued`), `/backtesting/run` (`202 queued`), `/settings` (`200`).
- **Frontend ESLint**: Passed (`npm run lint` — 0 warnings, 0 errors).
- **Frontend Vitest**: 3/3 passed (`npm run test`).
- **Frontend TypeScript & Vite Build**: Passed (`npm run build` — `tsc --noEmit` + production bundle in 16.50s).
