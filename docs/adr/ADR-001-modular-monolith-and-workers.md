# ADR-001: Modular Monolith with Independently Executable ARQ Workers

## Status
Accepted

## Context
The application requires low-latency REST endpoints for the research dashboard alongside heavy background workloads (periodic market ingestion, TimesFM 2.5 PyTorch inference, historical backtesting, and SMS dispatch). Introducing microservices or Kafka would create unnecessary operational overhead for a personal single-owner system.

## Decision
Build the backend as a domain-oriented **modular monolith** in FastAPI (`backend/app/`) paired with **Redis + ARQ** workers (`backend/workers/`).
- HTTP endpoints remain non-blocking and never load TimesFM or run multi-year backtests synchronously.
- Long-running jobs enqueue tasks into Redis and immediately return job/run identifiers.
- A dedicated worker process loads the TimesFM 2.5 model once at startup and reuses it across jobs.

## Consequences
- Simple deployment via Docker Compose (API + Worker + Postgres + Redis).
- Clean domain boundaries allow future extraction of TimesFM inference to a separate GPU container if needed without changing API contracts.
