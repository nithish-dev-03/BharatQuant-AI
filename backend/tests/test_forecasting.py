from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from app.core.exceptions import ValidationDomainError
from app.forecasting.evaluation.baselines import (
    drift_baseline,
    moving_average_baseline,
    persistence_baseline,
)
from app.forecasting.evaluation.metrics import walk_forward_evaluate
from app.forecasting.timesfm.config import get_profile_config
from app.forecasting.timesfm.inference import run_forecast_inference
from app.forecasting.timesfm.model_loader import LightweightExperimentalFallback
from app.forecasting.timesfm.postprocessing import generate_future_session_timestamps
from app.forecasting.timesfm.preprocessing import prepare_close_series
from app.market_data.calendar import is_trading_day, to_ist
from app.market_data.ingestion.service import MarketIngestionService
from app.market_data.mock_provider import MockMarketDataProvider


def test_daily_and_intraday_configs_are_independent() -> None:
    daily = get_profile_config("1d")
    intraday = get_profile_config("15m")
    assert daily.supported_horizons == (1, 3, 5)
    assert intraday.supported_horizons == (1, 2, 4)
    assert daily.timeframe != intraday.timeframe


def test_preprocessing_prevents_future_leakage_and_validates_inputs() -> None:
    base = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    df = pd.DataFrame(
        {
            "candle_time": [base + timedelta(days=i) for i in range(60)],
            "close": np.linspace(100.0, 160.0, 60),
            "is_complete": [True] * 60,
        }
    )
    cutoff = base + timedelta(days=49)
    prepared = prepare_close_series("RELIANCE", "1d", df, max_context=512, cutoff_time=cutoff)
    assert len(prepared.values) == 50
    assert prepared.input_cutoff == cutoff

    with pytest.raises(ValidationDomainError):
        prepare_close_series("RELIANCE", "1d", df.iloc[:10], max_context=512)


def test_inference_baselines_and_walk_forward_evaluation() -> None:
    series_vals = np.linspace(1000.0, 1120.0, 80).astype(np.float32)
    df = pd.DataFrame(
        {
            "candle_time": [
                datetime(2026, 1, 1, 10, 0, tzinfo=UTC) + timedelta(days=i) for i in range(80)
            ],
            "close": series_vals,
            "is_complete": [True] * 80,
        }
    )
    prepared = prepare_close_series("INFY", "1d", df, max_context=512)
    backend = LightweightExperimentalFallback()
    res = run_forecast_inference(backend, prepared, horizon=5)
    assert res.point_forecast.shape == (5,)
    assert res.quantile_forecast.shape == (5, 10)
    assert np.all(res.q10 <= res.q50)
    assert np.all(res.q50 <= res.q90)

    assert len(persistence_baseline(series_vals, 3)) == 3
    assert len(moving_average_baseline(series_vals, 3)) == 3
    assert len(drift_baseline(series_vals, 3)) == 3

    ev = walk_forward_evaluate(series_vals, backend, horizon=3)
    assert ev.mae is not None and ev.mae >= 0
    assert ev.rmse is not None and ev.rmse >= 0
    assert "persistence" in ev.baselines
    assert "moving_average" in ev.baselines
    assert "drift" in ev.baselines


def test_future_timestamps_respect_nse_holidays() -> None:
    # Friday 2026-01-23 15:30 IST skips Sat, Sun, and Mon Jan 26 Republic Day -> Tue Jan 27
    cutoff = datetime(2026, 1, 23, 10, 0, tzinfo=UTC)
    future = generate_future_session_timestamps(cutoff, "1d", horizon=3)
    assert len(future) == 3
    for dt in future:
        assert is_trading_day(to_ist(dt).date())
    assert to_ist(future[0]).date().isoformat() == "2026-01-27"


@pytest.mark.asyncio
async def test_forecast_endpoints(test_db_session, api_client, monkeypatch) -> None:
    svc = MarketIngestionService(provider=MockMarketDataProvider())
    await svc.sync_instruments_and_default_watchlist(test_db_session)

    async def fail_redis():
        raise ConnectionError("Redis not running in unit test")

    monkeypatch.setattr("app.api.v1.forecasts.get_arq_pool", fail_redis)

    run_resp = await api_client.post(
        "/api/v1/forecasts/NIFTY%2050/run",
        json={"timeframe": "1d", "horizon": 5, "run_evaluation": True},
    )
    assert run_resp.status_code == 202
    assert run_resp.json()["horizon"] == 5

    get_resp = await api_client.get("/api/v1/forecasts/NIFTY%2050?timeframe=1d")
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["is_experimental"] is True
    assert len(body["points"]) == 5
    assert body["evaluation"] is not None
