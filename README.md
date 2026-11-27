# Indian Market AI Trading Assistant (V1) — BharatQuant AI

A personal, **read-only** Indian stock market research, technical analysis, backtesting, and experimental AI forecasting platform covering NSE & BSE indices (`NIFTY 50`, `SENSEX`) and NSE-listed equities.

> **Important Restrictions & Disclaimers**
> - Exclusively a **read-only market research and analytical platform**.
> - Does **not** integrate Groww or any brokerage, does **not** place orders, and does **not** manage portfolios.
> - TimesFM 2.5 forecasts are **experimental** research estimates—never guaranteed returns or financial advice.
> - Market data is **delayed** (15m default) and clearly distinguished from live trading feeds.

## Stack

- **Frontend**: React 18, TypeScript (strict), Vite, Ant Design, Tailwind CSS, Redux Toolkit, TanStack React Query, React Router, React Hook Form + Zod, TradingView Lightweight Charts, Vitest.
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x (`asyncpg`), PostgreSQL 16, Alembic, Redis 7, ARQ, HTTPX, Pandas, NumPy, Scikit-learn, Pytest, Ruff.
- **AI/ML**: Google Research TimesFM 2.5 (`google/timesfm-2.5-200m-pytorch`, class `timesfm.TimesFM_2p5_200M_torch`).
- **Notifications**: MSG91 v5 Flow API (DLT-compliant) + Mock SMS provider (disabled by default: `SMS_ENABLED=false`).

## Quick Start (Local Development)

1. **Copy environment template**:
   ```bash
   cp .env.example .env
   ```

2. **Start PostgreSQL & Redis**:
   ```bash
   docker compose up -d postgres redis
   ```

3. **Run Backend Migrations & API**:
   ```bash
   cd backend
   uv sync --extra dev
   uv run alembic upgrade head
   uv run uvicorn app.main:app --reload --port 8000
   ```

4. **Run Background Worker (Optional in Dev / Required for Async Queue & Real TimesFM)**:
   ```bash
   cd backend
   uv run arq workers.main.WorkerSettings
   ```

5. **Run Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open http://localhost:5173

## Enabling Real TimesFM 2.5 Inference

Install the optional ML dependencies (`timesfm[torch]` and `torch`) inside `backend/`:
```bash
cd backend
uv sync --extra dev --extra ml
```
Set in `.env`:
```env
TIMESFM_LOAD_REAL_WEIGHTS=true
TIMESFM_DEVICE=auto   # auto | cuda | cpu
```
The ARQ worker downloads `google/timesfm-2.5-200m-pytorch` (~800 MB) once into `HF_HOME` and falls back automatically to CPU if CUDA is unavailable or encounters OOM.

## Testing & Linting

```bash
# Backend
cd backend
uv run ruff check .
uv run pytest -v

# Frontend
cd frontend
npm run lint
npm run test
npm run build
```

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [Architecture Decision Records](docs/adr/)
- [Provider Integration Guide (TrueData & MSG91)](docs/PROVIDERS.md)
- [Deployment, Backup & Restore Guide](docs/DEPLOYMENT.md)
- [Project Status](PROJECT_STATUS.md)
