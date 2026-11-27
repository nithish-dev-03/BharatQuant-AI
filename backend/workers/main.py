import logging

from arq import cron

from app.core.config import get_settings
from app.core.database import dispose_db
from app.core.logging import configure_logging
from app.core.redis import close_redis, get_redis_settings
from app.forecasting.timesfm.model_loader import get_model_manager
from workers.backtesting import run_backtest_job
from workers.forecasting import run_forecast_job, scheduled_batch_forecast_job
from workers.ingestion import ingest_market_data_job, sync_instruments_job
from workers.strategies import evaluate_strategies_job

logger = logging.getLogger(__name__)


async def startup(ctx: dict) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("ARQ worker starting up (env=%s)", settings.app_env)
    # Warm up model once at worker startup when real weights are enabled
    if settings.timesfm_load_real_weights:
        get_model_manager().get_forecaster("1d", settings)
    ctx["ready"] = True


async def shutdown(_ctx: dict) -> None:
    await close_redis()
    await dispose_db()


class WorkerSettings:
    functions = [
        sync_instruments_job,
        ingest_market_data_job,
        run_forecast_job,
        scheduled_batch_forecast_job,
        evaluate_strategies_job,
        run_backtest_job,
    ]
    # Schedules specified in UTC corresponding to NSE/BSE IST market sessions:
    # 09:30–15:45 IST == 04:00–10:15 UTC; EOD 16:00 IST == 10:30 UTC
    cron_jobs = [
        cron(ingest_market_data_job, minute={5, 20, 35, 50}, hour=set(range(4, 11))),
        cron(scheduled_batch_forecast_job, hour=10, minute=40),
        cron(evaluate_strategies_job, hour=10, minute=50),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = get_redis_settings()
    max_jobs = 4
    job_timeout = 600
