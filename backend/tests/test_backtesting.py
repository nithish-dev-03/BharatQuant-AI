from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from app.backtesting.costs import CostModel
from app.backtesting.execution_simulator import simulate_strategy_backtest
from app.backtesting.walk_forward import run_walk_forward_backtest
from app.market_data.ingestion.service import MarketIngestionService
from app.market_data.mock_provider import MockMarketDataProvider
from app.strategies.trend_following import TrendFollowingStrategy


def _make_oscillating_series(rows: int = 160) -> pd.DataFrame:
    base = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    idx = np.arange(rows, dtype=float)
    closes = 1000.0 + idx * 1.2 + np.sin(idx / 7.0) * 45.0
    return pd.DataFrame(
        {
            "candle_time": [base + timedelta(days=int(i)) for i in idx],
            "open": closes - 2.0,
            "high": closes + 9.0,
            "low": closes - 9.0,
            "close": closes,
            "volume": [150_000] * rows,
        }
    )


def test_cost_model_and_backtest_simulation_no_lookahead() -> None:
    cm = CostModel(transaction_cost_bps=10.0, slippage_bps=5.0)
    assert cm.apply_entry_slippage(1000.0) > 1000.0
    assert cm.apply_exit_slippage(1000.0) < 1000.0
    assert cm.commission(100_000.0) == pytest.approx(100.0)

    df = _make_oscillating_series(180)
    res = simulate_strategy_backtest(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        candles_df=df,
        strategy=TrendFollowingStrategy(),
        initial_capital=100_000.0,
    )
    metrics = res["metrics"]
    assert metrics["num_trades"] >= 1
    assert len(res["equity_curve"]) == 180
    assert metrics["max_drawdown_pct"] >= 0.0

    wf = run_walk_forward_backtest(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        candles_df=df,
        strategy=TrendFollowingStrategy(),
    )
    assert wf["in_sample"] is not None
    assert wf["out_of_sample"] is not None


@pytest.mark.asyncio
async def test_backtesting_endpoints(test_db_session, api_client, monkeypatch) -> None:
    svc = MarketIngestionService(provider=MockMarketDataProvider())
    await svc.sync_instruments_and_default_watchlist(test_db_session)

    async def fail_redis():
        raise ConnectionError("Redis offline in test")

    monkeypatch.setattr("app.api.v1.backtesting.get_arq_pool", fail_redis)

    run_resp = await api_client.post(
        "/api/v1/backtesting/run",
        json={
            "symbol": "TCS",
            "strategy_code": "trend_following",
            "timeframe": "1d",
            "initial_capital": 200_000.0,
        },
    )
    assert run_resp.status_code == 202
    data = run_resp.json()
    assert data["status"] == "completed"
    assert data["metrics"]["initial_capital"] == 200_000.0

    list_resp = await api_client.get("/api/v1/backtesting/runs")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    detail_resp = await api_client.get(f"/api/v1/backtesting/runs/{data['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == data["id"]
