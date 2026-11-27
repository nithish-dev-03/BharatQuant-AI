# ADR-002: Market Data Provider Abstraction & Delayed-Data Semantics

## Status
Accepted

## Context
TrueData is the primary licensed market data provider for delayed Indian equities and indices, but credentials or specific subscription endpoints may vary or be unavailable in local development and CI. Scraping unofficial exchange endpoints is strictly prohibited.

## Decision
Define an async `MarketDataProvider` protocol/ABC (`backend/app/market_data/base.py`) returning normalized internal schemas (`NormalizedInstrument`, `NormalizedCandle`, `ProviderHealth`).
- Implement `TrueDataProvider` behind this interface using `httpx` with retry/backoff and documented configuration keys (marking unverified live endpoints clearly until verified against an active TrueData subscription).
- Implement `MockMarketDataProvider` generating deterministic, realistic NSE/BSE candles aligned to the Indian trading calendar for development, testing, and CI.
- Persist both `candle_time` (exchange event timestamp in UTC) and `received_at` (ingestion timestamp in UTC), and explicitly label delayed data across APIs and UI.

## Consequences
- Zero vendor lock-in; another licensed feed (e.g., NSE/BSE authorized vendor) can be swapped via `MarketDataProviderFactory`.
- All pipelines run deterministically in CI without external credentials.
