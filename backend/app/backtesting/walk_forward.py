import pandas as pd

from app.backtesting.execution_simulator import simulate_strategy_backtest
from app.strategies.base import TradingStrategy


def run_walk_forward_backtest(
    symbol: str,
    exchange: str,
    timeframe: str,
    candles_df: pd.DataFrame,
    strategy: TradingStrategy,
    parameters: dict | None = None,
    in_sample_ratio: float = 0.65,
    initial_capital: float = 100_000.0,
    transaction_cost_bps: float = 10.0,
    slippage_bps: float = 5.0,
) -> dict:
    """Split history chronologically into in-sample and out-of-sample evaluation windows."""
    df = candles_df.sort_values("candle_time").reset_index(drop=True)
    split_idx = int(len(df) * in_sample_ratio)
    if split_idx < 60 or len(df) - split_idx < 60:
        return {"in_sample": None, "out_of_sample": None}

    in_res = simulate_strategy_backtest(
        symbol=symbol,
        exchange=exchange,
        timeframe=timeframe,
        candles_df=df.iloc[:split_idx],
        strategy=strategy,
        parameters=parameters,
        initial_capital=initial_capital,
        transaction_cost_bps=transaction_cost_bps,
        slippage_bps=slippage_bps,
    )
    out_res = simulate_strategy_backtest(
        symbol=symbol,
        exchange=exchange,
        timeframe=timeframe,
        candles_df=df.iloc[split_idx:],
        strategy=strategy,
        parameters=parameters,
        initial_capital=initial_capital,
        transaction_cost_bps=transaction_cost_bps,
        slippage_bps=slippage_bps,
    )
    return {
        "in_sample": in_res["metrics"],
        "out_of_sample": out_res["metrics"],
    }
