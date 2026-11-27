import dataclasses

import pandas as pd
from sqlalchemy import and_, asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.forecasting.evaluation.metrics import walk_forward_evaluate
from app.forecasting.timesfm.config import get_profile_config
from app.forecasting.timesfm.inference import run_forecast_inference
from app.forecasting.timesfm.model_loader import get_model_manager
from app.forecasting.timesfm.postprocessing import persist_forecast_result
from app.forecasting.timesfm.preprocessing import prepare_close_series
from app.forecasting.timesfm.schemas import (
    ForecastBundleOut,
    ForecastEvaluationOut,
    ForecastPointOut,
)
from app.models import Forecast, Instrument, ModelRun, OHLCVCandle


class ForecastingService:
    """Application-facing forecasting service coordinating TimesFM 2.5 and evaluation."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def generate_forecast_for_instrument(
        self,
        session: AsyncSession,
        instrument: Instrument,
        timeframe: str = "1d",
        horizon: int | None = None,
        run_evaluation: bool = True,
    ) -> ForecastBundleOut:
        profile = get_profile_config(timeframe, self.settings)
        target_horizon = horizon or profile.supported_horizons[-1]

        candles = list(
            (
                await session.execute(
                    select(OHLCVCandle)
                    .where(
                        and_(
                            OHLCVCandle.instrument_id == instrument.id,
                            OHLCVCandle.timeframe == timeframe,
                        )
                    )
                    .order_by(asc(OHLCVCandle.candle_time))
                )
            )
            .scalars()
            .all()
        )
        df = pd.DataFrame(
            [
                {
                    "candle_time": c.candle_time,
                    "close": float(c.close),
                    "is_complete": c.is_complete,
                }
                for c in candles
            ]
        )

        prepared = prepare_close_series(
            symbol=instrument.symbol,
            timeframe=timeframe,
            candles_df=df,
            max_context=profile.max_context,
        )
        backend = get_model_manager().get_forecaster(timeframe, self.settings)
        raw = run_forecast_inference(backend=backend, series=prepared, horizon=target_horizon)

        eval_out: ForecastEvaluationOut | None = None
        if run_evaluation:
            eval_out = walk_forward_evaluate(
                values=prepared.values,
                backend=backend,
                horizon=target_horizon,
            )

        config_dict = dataclasses.asdict(profile)
        if eval_out is not None:
            config_dict["evaluation"] = eval_out.model_dump()

        run, _records, points_out = await persist_forecast_result(
            session=session,
            instrument=instrument,
            raw=raw,
            input_cutoff=prepared.input_cutoff,
            configuration=config_dict,
        )

        return ForecastBundleOut(
            symbol=instrument.symbol,
            timeframe=timeframe,
            model_name=run.model_name,
            model_version=run.model_version,
            checkpoint=run.checkpoint,
            device=run.device,
            generated_at=run.completed_at or run.started_at,
            input_cutoff=prepared.input_cutoff,
            horizon=target_horizon,
            is_experimental=True,
            points=points_out,
            evaluation=eval_out,
        )

    async def get_latest_forecast(
        self,
        session: AsyncSession,
        instrument: Instrument,
        timeframe: str = "1d",
    ) -> ForecastBundleOut | None:
        latest_fc = (
            await session.execute(
                select(Forecast)
                .where(
                    and_(
                        Forecast.instrument_id == instrument.id,
                        Forecast.timeframe == timeframe,
                    )
                )
                .order_by(desc(Forecast.generated_at), asc(Forecast.step_index))
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_fc is None:
            return None

        run = await session.get(ModelRun, latest_fc.model_run_id)
        rows = list(
            (
                await session.execute(
                    select(Forecast)
                    .where(
                        and_(
                            Forecast.instrument_id == instrument.id,
                            Forecast.model_run_id == latest_fc.model_run_id,
                        )
                    )
                    .order_by(asc(Forecast.step_index))
                )
            )
            .scalars()
            .all()
        )
        eval_data = (run.configuration or {}).get("evaluation") if run else None

        return ForecastBundleOut(
            symbol=instrument.symbol,
            timeframe=timeframe,
            model_name=run.model_name if run else "timesfm-2.5",
            model_version=latest_fc.model_version,
            checkpoint=run.checkpoint if run else "google/timesfm-2.5-200m-pytorch",
            device=run.device if run else "cpu",
            generated_at=latest_fc.generated_at,
            input_cutoff=latest_fc.input_cutoff,
            horizon=latest_fc.forecast_horizon,
            is_experimental=latest_fc.is_experimental,
            points=[
                ForecastPointOut(
                    step_index=r.step_index,
                    forecast_for=r.forecast_for,
                    predicted_value=float(r.predicted_value),
                    lower_quantile=float(r.lower_quantile)
                    if r.lower_quantile is not None
                    else None,
                    upper_quantile=float(r.upper_quantile)
                    if r.upper_quantile is not None
                    else None,
                    quantiles=r.quantiles_json,
                )
                for r in rows
            ],
            evaluation=ForecastEvaluationOut(**eval_data) if eval_data else None,
        )
