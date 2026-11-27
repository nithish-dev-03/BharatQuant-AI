from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.forecasting.timesfm.config import TIMESFM_CHECKPOINT, TIMESFM_MODEL_VERSION
from app.forecasting.timesfm.inference import RawForecastResult
from app.forecasting.timesfm.schemas import ForecastPointOut
from app.market_data.calendar import (
    IST,
    MARKET_CLOSE_TIME,
    MARKET_OPEN_TIME,
    is_trading_day,
    to_ist,
)
from app.models import Forecast, Instrument, ModelRun


def generate_future_session_timestamps(
    input_cutoff: datetime,
    timeframe: str,
    horizon: int,
) -> list[datetime]:
    """Generate future exchange-aligned UTC timestamps after `input_cutoff`."""
    cutoff_ist = to_ist(input_cutoff)
    future: list[datetime] = []

    if timeframe == "1d":
        day = cutoff_ist.date() + timedelta(days=1)
        while len(future) < horizon:
            if is_trading_day(day):
                future.append(datetime.combine(day, MARKET_CLOSE_TIME, tzinfo=IST).astimezone(UTC))
            day += timedelta(days=1)
        return future

    if timeframe == "15m":
        cur = cutoff_ist + timedelta(minutes=15)
        while len(future) < horizon:
            d = cur.date()
            if not is_trading_day(d) or cur.time() >= MARKET_CLOSE_TIME:
                next_d = d + timedelta(days=1)
                while not is_trading_day(next_d):
                    next_d += timedelta(days=1)
                cur = datetime.combine(next_d, MARKET_OPEN_TIME, tzinfo=IST)
                continue
            if cur.time() < MARKET_OPEN_TIME:
                cur = datetime.combine(d, MARKET_OPEN_TIME, tzinfo=IST)
            future.append(cur.astimezone(UTC))
            cur += timedelta(minutes=15)
        return future

    raise ValueError(f"Unsupported timeframe: {timeframe}")


async def persist_forecast_result(
    session: AsyncSession,
    instrument: Instrument,
    raw: RawForecastResult,
    input_cutoff: datetime,
    configuration: dict,
) -> tuple[ModelRun, list[Forecast], list[ForecastPointOut]]:
    now = datetime.now(UTC)
    model_name = "timesfm-2.5" if raw.is_real_timesfm else "timesfm-2.5-dev-fallback"

    run = ModelRun(
        model_name=model_name,
        model_version=TIMESFM_MODEL_VERSION,
        checkpoint=TIMESFM_CHECKPOINT,
        timeframe=raw.timeframe,
        configuration={**configuration, "latency_ms": raw.latency_ms},
        device=raw.device,
        status="completed",
        started_at=now,
        completed_at=now,
    )
    session.add(run)
    await session.flush()

    future_timestamps = generate_future_session_timestamps(
        input_cutoff=input_cutoff,
        timeframe=raw.timeframe,
        horizon=raw.horizon,
    )

    records: list[Forecast] = []
    points_out: list[ForecastPointOut] = []

    for step in range(raw.horizon):
        q_row = raw.quantile_forecast[step]
        q_dict = {f"q{idx * 10}": round(float(q_row[idx]), 4) for idx in range(1, 10)}
        pred = round(float(raw.point_forecast[step]), 4)
        low_q = round(float(raw.q10[step]), 4)
        high_q = round(float(raw.q90[step]), 4)

        fc = Forecast(
            instrument_id=instrument.id,
            model_run_id=run.id,
            timeframe=raw.timeframe,
            forecast_horizon=raw.horizon,
            step_index=step + 1,
            forecast_for=future_timestamps[step],
            predicted_value=Decimal(f"{pred:.4f}"),
            lower_quantile=Decimal(f"{low_q:.4f}"),
            upper_quantile=Decimal(f"{high_q:.4f}"),
            quantiles_json=q_dict,
            generated_at=now,
            input_cutoff=input_cutoff,
            model_version=TIMESFM_MODEL_VERSION,
            is_experimental=True,
        )
        session.add(fc)
        records.append(fc)
        points_out.append(
            ForecastPointOut(
                step_index=step + 1,
                forecast_for=future_timestamps[step],
                predicted_value=pred,
                lower_quantile=low_q,
                upper_quantile=high_q,
                quantiles=q_dict,
            )
        )

    await session.commit()
    return run, records, points_out
