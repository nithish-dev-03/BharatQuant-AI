# Implementation Plan — Indian Market AI Trading Assistant (V1)

## Phases & Milestones

### Phase 0: Repository Inspection & Architecture
- Inspect system hardware, Python 3.12, Node 20, Docker, and official Google Research `timesfm` repository.
- Document system architecture, database schema, ADRs, and initial `PROJECT_STATUS.md`.

### Phase 1: Foundation
- Initialize `backend/` with `uv`, FastAPI, Pydantic Settings, SQLAlchemy 2.x (`asyncpg`), Alembic, Redis, ARQ, Ruff, Pytest.
- Initialize `frontend/` with Vite, React, TypeScript (strict), Ant Design, Tailwind CSS, Redux Toolkit, React Query, React Router, Vitest.
- Configure `docker-compose.yml` (PostgreSQL, Redis, backend, worker, frontend) with persistent volumes and health checks.
- Implement `/api/v1/health` and `/api/v1/health/ready`, database migrations, and frontend layout shell.

### Phase 2: Market Data Ingestion & Instrument Master
- Implement `MarketDataProvider` abstract interface (`get_historical_candles`, `get_latest_candle`, `get_instruments`, `health_check`).
- Implement `MockMarketDataProvider` (deterministic NSE/BSE seeded indices & equities) and `TrueDataProvider` adapter (with documented configuration placeholders, retry/backoff, and rate-limit handling).
- Implement NSE/BSE trading calendar (`Asia/Kolkata`, weekend/holiday awareness, session boundaries).
- Implement idempotent bulk candle ingestion, OHLCV validation, freshness tracking, and ingestion audit logs.
- Expose `/api/v1/instruments`, `/api/v1/watchlists`, and `/api/v1/market/*` endpoints.

### Phase 3: Technical Indicators & Strategy Engine
- Implement pure, vectorized indicators: EMA 20, EMA 50, RSI 14, MACD (12/26/9), ATR 14, Volume SMA 20.
- Persist `technical_indicator_snapshots` and serve alongside candle data.
- Implement Strategy A (Trend Following), Strategy B (Momentum), Strategy C (Volume Breakout), and Risk Rules (rejecting stale/incomplete/insufficient data).
- Expose `/api/v1/strategies` and `/api/v1/signals`.

### Phase 4: TimesFM 2.5 Forecasting Engine
- Implement `app/forecasting/timesfm/` (`config.py`, `model_loader.py`, `preprocessing.py`, `inference.py`, `postprocessing.py`, `schemas.py`, `service.py`) aligned with `google-research/timesfm` (`TimesFM_2p5_200M_torch`, checkpoint `google/timesfm-2.5-200m-pytorch`).
- Configure separate pipelines for Daily (horizons: 1, 3, 5 sessions) and 15-minute Intraday (horizons: 1, 2, 4 bars).
- Implement configurable device selection (`auto` / `cuda` / `cpu`) with CPU fallback and memory/latency logging.
- Implement statistical baselines (Persistence, Moving Average, Drift) and chronological walk-forward evaluation (MAE, RMSE, MAPE, Directional Accuracy, 80% Quantile Coverage).
- Expose `/api/v1/forecasts/{symbol}` and `/api/v1/forecasts/{symbol}/run` (via ARQ job).

### Phase 5: Backtesting Engine
- Implement event-driven/bar-by-bar chronological simulator preventing lookahead bias and respecting delayed-data availability.
- Support brokerage/exchange transaction costs (STT, brokerage, stamp/GST approximation configurable), slippage, and position sizing.
- Compute equity curve, drawdown curve, win rate, profit factor, net return, max drawdown, Sharpe ratio, average trade return, and walk-forward splits.
- Expose `/api/v1/backtesting/run`, `/api/v1/backtesting/runs`, `/api/v1/backtesting/runs/{id}`.

### Phase 6: SMS Notification Engine & ARQ Workers
- Implement `SMSProvider` interface, `MockSMSProvider`, and `MSG91SMSProvider` (v5 Flow API with DLT `template_id`, `sender`, `authkey`).
- Implement Redis-backed cooldowns, signal material-change deduplication, template rendering, and sensitive-value log redaction.
- Implement ARQ worker entrypoint (`workers/main.py`) with separate job functions and NSE/BSE calendar-aware cron scheduling.
- Expose `/api/v1/alerts` and `/api/v1/settings`.

### Phase 7: Frontend Integration
- Build all 9 pages with route-based `React.lazy` splitting and dynamic chart loading:
  1. Dashboard
  2. Market Overview
  3. Watchlist
  4. Stock/Index Analysis (TradingView Lightweight Charts with Candlesticks, Volume, EMA 20/50, RSI, MACD, Forecast overlay)
  5. AI Forecasting (Point + Quantile bands, Baselines comparison, Evaluation metrics, Experimental warning)
  6. Strategy Analysis (Signals, Reasons, Risk classification, Data freshness)
  7. Backtesting (Run configurator, Strategy comparison, Equity & Drawdown charts, Trade log)
  8. Alerts (Delivery history, Provider message ID, Retries)
  9. Settings (Theme, Watchlist, Market Data, Forecasting, Strategy Params, SMS toggles)

### Phase 8: Stabilization & Verification
- Run full `pytest`, `ruff`, `vitest`, `eslint`, `tsc --noEmit`, and production Vite build.
- Verify Docker Compose / PostgreSQL / Redis / FastAPI / Worker / Frontend end-to-end.
- Update `README.md`, `PROJECT_STATUS.md`, and integration docs.
