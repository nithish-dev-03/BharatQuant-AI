# Indian Market AI Trading Assistant (V1) — Architecture

> **Disclaimer**: This application is exclusively a **read-only market research and analytical platform**. It does **not** connect to any broker (no Groww or other brokerages), does **not** place orders, and does **not** provide financial advice or guaranteed predictions.

## 1. System Architecture Overview

The platform is built as a **modular monolith** with **independently executable background workers** using Python 3.12 (FastAPI + SQLAlchemy 2.x + ARQ), PostgreSQL, Redis, PyTorch + Google TimesFM 2.5, and a React + TypeScript + Vite frontend.

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + TS + Vite + AntD + Tailwind + Lightweight Charts)"]
        UI["9 Views (Dashboard, Market, Watchlist, Analysis, Forecasts, Strategies, Backtesting, Alerts, Settings)"]
        RQ["TanStack React Query (Server State)"]
        RTK["Redux Toolkit (Theme, Sidebar, Selected Symbol/Timeframe)"]
    end

    subgraph API["FastAPI Backend (Domain-Oriented Modular Monolith)"]
        Routes["REST API /api/v1/*"]
        Auth["Optional Owner Access Token Middleware"]
        Services["Application Services & Domain Engines"]
        Repos["Async Repositories (SQLAlchemy 2.x)"]
    end

    subgraph Workers["ARQ Background Workers (Redis Queue)"]
        IngestW["Market Data & Calendar Worker"]
        TechW["Indicators & Strategy Worker"]
        TimesFMW["TimesFM 2.5 Dedicated Inference Worker"]
        BacktestW["Backtesting & Walk-Forward Worker"]
        NotifyW["SMS Notification Worker (MSG91 / Mock)"]
    end

    subgraph Data["Persistence & Cache"]
        PG[("PostgreSQL 16 (UTC Timestamps, NUMERIC Prices)")]
        RD[("Redis 7 (ARQ Queue, Cache, Cooldown Locks)")]
    end

    subgraph External["External Integrations (Server-Side Only)"]
        TD["TrueData Provider / Deterministic Mock"]
        HF["HuggingFace Checkpoint (google/timesfm-2.5-200m-pytorch)"]
        MSG["MSG91 v5 Flow API / Mock SMS"]
    end

    UI --> RQ --> Routes
    UI --> RTK
    Routes --> Auth --> Services
    Services --> Repos --> PG
    Services --> RD
    Routes -- "Enqueue Long Jobs" --> RD
    RD --> IngestW & TechW & TimesFMW & BacktestW & NotifyW
    IngestW --> TD
    TimesFMW --> HF
    NotifyW --> MSG
    IngestW & TechW & TimesFMW & BacktestW & NotifyW --> PG
```

## 2. Strict Architectural Boundaries

1. **Presentation (`frontend/`)**: Never communicates with external market/SMS providers or the database directly. Only consumes `VITE_API_BASE_URL` (no secrets).
2. **API Layer (`backend/app/api/v1/`)**: Thin HTTP controllers validating inputs via Pydantic v2, delegating to application services, and returning job IDs for heavy operations (TimesFM inference, backtesting).
3. **Application & Domain (`backend/app/market_data`, `indicators`, `strategies`, `forecasting`, `backtesting`, `notifications`)**: Pure, independently testable domain logic separated from FastAPI transport.
4. **Repositories & Models (`backend/app/models`, `repositories`)**: Async SQLAlchemy 2.x models with PostgreSQL UTC timestamps (`TIMESTAMPTZ`) and `NUMERIC(18, 4)` price precision.
5. **Workers (`backend/workers/`)**: ARQ worker processes isolate heavy CPU/GPU workloads (TimesFM 2.5 model loaded once at worker startup) and scheduled market-session tasks (`Asia/Kolkata` trading calendar).

## 3. Data Flow & Timezone Guarantees

- **Exchange Timezone**: All NSE/BSE market session checks, trading calendar holidays, and intraday 15m bar boundaries operate in `Asia/Kolkata` (IST, UTC+05:30).
- **Database Storage**: All `candle_time`, `received_at`, `generated_at`, and `data_cutoff` timestamps are normalized to **UTC** (`DateTime(timezone=True)`).
- **Delayed Data Transparency**: Every candle tracks `candle_time` (market event time), `received_at` (ingestion time), `provider`, and `delay_seconds`. Delayed data is never labeled as live.
- **No Lookahead Bias**: Both TimesFM evaluation and strategy backtesting enforce strict `data_cutoff` boundaries so future candles never leak into features, normalization, or signals.

## 4. Database Entity Relationship Diagram

```mermaid
erDiagram
    INSTRUMENTS ||--o{ WATCHLIST_ITEMS : "listed_in"
    WATCHLISTS ||--o{ WATCHLIST_ITEMS : "contains"
    INSTRUMENTS ||--o{ OHLCV_CANDLES : "has"
    INSTRUMENTS ||--o{ INDICATOR_SNAPSHOTS : "computes"
    INSTRUMENTS ||--o{ FORECASTS : "forecasts"
    MODEL_RUNS ||--o{ FORECASTS : "produces"
    INSTRUMENTS ||--o{ STRATEGY_SIGNALS : "evaluates"
    STRATEGY_DEFINITIONS ||--o{ STRATEGY_SIGNALS : "generates"
    FORECASTS ||--o{ STRATEGY_SIGNALS : "informs"
    INSTRUMENTS ||--o{ BACKTEST_RUNS : "simulates"
    STRATEGY_DEFINITIONS ||--o{ BACKTEST_RUNS : "tested_by"
    STRATEGY_SIGNALS ||--o{ ALERTS : "triggers"
    ALERTS ||--o{ ALERT_DELIVERIES : "dispatches"
    INSTRUMENTS ||--o{ MARKET_DATA_INGESTION_RUNS : "audits"
```

## 5. Security & Reliability

- **No Brokerage Access**: Zero brokerage SDKs, credentials, or order-execution paths.
- **Secret Handling**: Pydantic Settings loads secrets from environment variables; logs redact auth keys, tokens, and mask recipient phone numbers.
- **Single-Owner Protection**: Optional `APP_ACCESS_TOKEN` bearer guard for remote deployments; CORS allowlist; request size limits; no public registration.
- **SMS Safety**: `SMS_ENABLED=false` and `SMS_PROVIDER=mock` by default in development/testing.
