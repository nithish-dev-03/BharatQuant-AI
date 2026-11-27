from app.backtesting.engine import BacktestingService
from app.core.database import get_session_factory
from app.models import BacktestingRun


async def run_backtest_job(_ctx: dict, run_id: int) -> str:
    async with get_session_factory()() as session:
        run = await session.get(BacktestingRun, run_id)
        if run is None:
            return "not_found"
        await BacktestingService().execute_backtest_run(session, run)
        return run.status
