from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.market_data.base import NormalizedCandle
from app.market_data.calendar import (
    IST,
    generate_session_timestamps,
    is_market_open,
    is_trading_day,
)
from app.market_data.ingestion.service import MarketIngestionService
from app.market_data.ingestion.validation import detect_missing_candles, validate_candles
from app.market_data.mock_provider import MockMarketDataProvider
from app.market_data.truedata.authentication import TrueDataAuthClient
from app.market_data.truedata.mapper import map_truedata_bars


def test_trading_calendar_weekends_and_holidays() -> None:
    # 2026-01-26 is Republic Day (Monday)
    assert is_trading_day(date(2026, 1, 26)) is False
    # 2026-01-24 is Saturday
    assert is_trading_day(date(2026, 1, 24)) is False
    # 2026-01-27 is Tuesday (regular trading day)
    assert is_trading_day(date(2026, 1, 27)) is True

    ist_open = datetime(2026, 1, 27, 10, 0, tzinfo=IST).astimezone(UTC)
    open_flag, _ = is_market_open(ist_open)
    assert open_flag is True

    ist_closed = datetime(2026, 1, 27, 16, 0, tzinfo=IST).astimezone(UTC)
    closed_flag, _ = is_market_open(ist_closed)
    assert closed_flag is False


def test_intraday_session_timestamps_skip_holidays() -> None:
    start_utc = datetime(2026, 1, 25, 0, 0, tzinfo=UTC)
    end_utc = datetime(2026, 1, 27, 18, 0, tzinfo=UTC)
    ts = generate_session_timestamps(start_utc, end_utc, "15m")
    # Only 2026-01-27 (25 bars from 09:15 to 15:15 IST inclusive)
    assert len(ts) == 25


def test_candle_validation_and_missing_detection() -> None:
    now = datetime.now(UTC)
    valid = NormalizedCandle(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        candle_time=datetime(2026, 1, 27, 10, 0, tzinfo=UTC),
        received_at=now,
        open=Decimal("1200"),
        high=Decimal("1220"),
        low=Decimal("1190"),
        close=Decimal("1210"),
        volume=10000,
        provider="mock",
    )
    invalid_ohlc = valid.model_copy(update={"high": Decimal("1100")})
    summary = validate_candles([valid, invalid_ohlc, valid])
    assert len(summary.valid_candles) == 1
    assert summary.rejected_count == 1

    # Missing check across Jan 26 holiday + Jan 27 session
    missing = detect_missing_candles(
        summary.valid_candles,
        "1d",
        datetime(2026, 1, 26, 0, 0, tzinfo=UTC),
        datetime(2026, 1, 27, 12, 0, tzinfo=UTC),
    )
    assert len(missing) == 0


def test_truedata_mapper_and_unconfigured_auth() -> None:
    mapped = map_truedata_bars(
        records=[
            {
                "timestamp": "2026-01-27T15:30:00+05:30",
                "open": 24100.5,
                "high": 24210.0,
                "low": 24050.0,
                "close": 24180.25,
                "volume": 0,
            }
        ],
        symbol="NIFTY 50",
        exchange="NSE",
        timeframe="1d",
    )
    assert len(mapped) == 1
    assert mapped[0].candle_time.tzinfo == UTC
    assert mapped[0].provider == "truedata"

    auth = TrueDataAuthClient("https://auth.truedata.in/token", None, None)
    assert auth.is_configured is False


@pytest.mark.asyncio
async def test_idempotent_ingestion_and_market_apis(test_db_session, api_client) -> None:
    svc = MarketIngestionService(provider=MockMarketDataProvider())
    instruments = await svc.sync_instruments_and_default_watchlist(test_db_session)
    assert len(instruments) >= 15

    nifty = next(i for i in instruments if i.symbol == "NIFTY 50")
    inserted_first = await svc.ingest_symbol_candles(
        test_db_session, nifty, timeframe="1d", lookback_days=60
    )
    inserted_second = await svc.ingest_symbol_candles(
        test_db_session, nifty, timeframe="1d", lookback_days=60
    )
    assert inserted_first > 20
    assert inserted_second == 0

    # Test API endpoints
    inst_resp = await api_client.get("/api/v1/instruments?search=RELIANCE")
    assert inst_resp.status_code == 200
    assert inst_resp.json()["items"][0]["symbol"] == "RELIANCE"

    wl_resp = await api_client.get("/api/v1/watchlists")
    assert wl_resp.status_code == 200
    assert len(wl_resp.json()[0]["items"]) >= 10

    add_resp = await api_client.post("/api/v1/watchlists/items", json={"symbol": "WIPRO"})
    assert add_resp.status_code == 201
    item_id = add_resp.json()["item_id"]

    dup_resp = await api_client.post("/api/v1/watchlists/items", json={"symbol": "WIPRO"})
    assert dup_resp.status_code == 409

    del_resp = await api_client.delete(f"/api/v1/watchlists/items/{item_id}")
    assert del_resp.status_code == 204

    candles_resp = await api_client.get("/api/v1/market/NIFTY%2050/candles?timeframe=1d&limit=30")
    assert candles_resp.status_code == 200
    assert candles_resp.json()["is_delayed"] is True
    assert len(candles_resp.json()["items"]) > 0

    status_resp = await api_client.get("/api/v1/market/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["delay_minutes"] == 15
