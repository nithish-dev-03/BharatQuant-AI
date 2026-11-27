from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from app.indicators.atr import compute_atr
from app.indicators.ema import compute_ema
from app.indicators.macd import compute_macd
from app.indicators.rsi import compute_rsi
from app.indicators.service import compute_indicator_dataframe
from app.indicators.volume import compute_volume_sma
from app.market_data.ingestion.service import MarketIngestionService
from app.market_data.mock_provider import MockMarketDataProvider
from app.strategies.base import StrategyContext
from app.strategies.breakout import VolumeBreakoutStrategy
from app.strategies.momentum import MomentumStrategy
from app.strategies.trend_following import TrendFollowingStrategy


def _make_uptrend_df(rows: int = 80) -> pd.DataFrame:
    base_time = datetime.now(UTC) - timedelta(days=rows)
    closes = np.linspace(1000.0, 1300.0, rows)
    closes[-1] = 1320.0
    return pd.DataFrame(
        {
            "candle_time": [base_time + timedelta(days=i) for i in range(rows)],
            "open": closes - 3.0,
            "high": closes + 8.0,
            "low": closes - 6.0,
            "close": closes,
            "volume": [100_000] * (rows - 1) + [220_000],
        }
    )


def test_indicator_calculations() -> None:
    df = _make_uptrend_df(80)
    ema20 = compute_ema(df["close"], 20)
    ema50 = compute_ema(df["close"], 50)
    rsi = compute_rsi(df["close"], 14)
    macd_line, sig_line, hist = compute_macd(df["close"])
    atr = compute_atr(df["high"], df["low"], df["close"], 14)
    vsma = compute_volume_sma(df["volume"], 20)

    assert ema20.iloc[-1] > ema50.iloc[-1]
    assert rsi.iloc[-1] > 70.0
    assert macd_line.iloc[-1] > sig_line.iloc[-1]
    assert hist.iloc[-1] > 0
    assert atr.iloc[-1] > 0
    assert vsma.iloc[-1] > 100_000


def test_strategies_handle_bullish_and_stale_or_insufficient_data() -> None:
    df = compute_indicator_dataframe(_make_uptrend_df(80))
    now = datetime.now(UTC)
    ctx = StrategyContext(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        candles_with_indicators=df,
        data_cutoff=now - timedelta(hours=1),
        latest_is_complete=True,
        forecast_direction="UPWARD",
    )
    trend_res = TrendFollowingStrategy().evaluate(ctx)
    assert trend_res.signal == "BULLISH_SETUP"
    assert trend_res.trend == "BULLISH"
    assert len(trend_res.reasons) >= 2

    breakout_res = VolumeBreakoutStrategy().evaluate(ctx)
    assert breakout_res.signal == "BULLISH_SETUP"

    # Insufficient data
    short_ctx = StrategyContext(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        candles_with_indicators=df.iloc[:10],
        data_cutoff=now,
    )
    assert MomentumStrategy().evaluate(short_ctx).signal == "INSUFFICIENT_DATA"

    # Incomplete candle blocked by risk rules
    incomplete_ctx = StrategyContext(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        candles_with_indicators=df,
        data_cutoff=now,
        latest_is_complete=False,
    )
    res_blocked = TrendFollowingStrategy().evaluate(incomplete_ctx)
    assert res_blocked.signal == "STALE_DATA"
    assert res_blocked.risk_level == "BLOCKED"


@pytest.mark.asyncio
async def test_strategy_and_signal_endpoints(test_db_session, api_client) -> None:
    svc = MarketIngestionService(provider=MockMarketDataProvider())
    await svc.sync_instruments_and_default_watchlist(test_db_session)

    strat_resp = await api_client.get("/api/v1/strategies")
    assert strat_resp.status_code == 200
    assert len(strat_resp.json()) == 3

    eval_resp = await api_client.post(
        "/api/v1/signals/evaluate", json={"symbol": "RELIANCE", "timeframe": "1d"}
    )
    assert eval_resp.status_code == 200
    items = eval_resp.json()
    assert len(items) == 3
    assert items[0]["symbol"] == "RELIANCE"
