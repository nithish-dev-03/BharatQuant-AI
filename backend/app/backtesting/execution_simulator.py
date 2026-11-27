import pandas as pd

from app.backtesting.costs import CostModel
from app.backtesting.metrics import compute_backtest_metrics
from app.backtesting.portfolio import PortfolioState
from app.indicators.service import compute_indicator_dataframe
from app.strategies.base import StrategyContext, TradingStrategy


def simulate_strategy_backtest(
    symbol: str,
    exchange: str,
    timeframe: str,
    candles_df: pd.DataFrame,
    strategy: TradingStrategy,
    parameters: dict | None = None,
    initial_capital: float = 100_000.0,
    position_size_pct: float = 0.95,
    transaction_cost_bps: float = 10.0,
    slippage_bps: float = 5.0,
    warmup_bars: int = 55,
    delay_bars: int = 1,
) -> dict:
    """Chronological bar-by-bar simulator preventing lookahead bias.

    Signal evaluated at bar `t` close using only candles[0 : t+1] is executed at
    bar `t + delay_bars` open (respecting delayed-data execution lag).
    """
    df = candles_df.sort_values("candle_time").reset_index(drop=True).copy()
    ind_df = compute_indicator_dataframe(df)
    cost_model = CostModel(
        transaction_cost_bps=transaction_cost_bps,
        slippage_bps=slippage_bps,
    )
    portfolio = PortfolioState(initial_capital=initial_capital, cash=initial_capital)

    trades: list[dict] = []
    equity_curve: list[dict] = []
    peak_equity = initial_capital
    pending_action: str | None = None  # "ENTER" | "EXIT"
    pending_exec_idx: int | None = None
    merged_params = {**strategy.default_parameters, **(parameters or {})}

    for idx in range(len(ind_df)):
        row = ind_df.iloc[idx]
        bar_time = row["candle_time"].isoformat()
        open_price = float(row["open"])
        close_price = float(row["close"])

        # Execute pending order triggered on earlier bar
        if pending_action is not None and pending_exec_idx == idx:
            if pending_action == "ENTER" and portfolio.position_qty == 0:
                exec_price = cost_model.apply_entry_slippage(open_price)
                alloc = portfolio.cash * min(max(position_size_pct, 0.05), 1.0)
                qty = int(alloc // exec_price)
                if qty > 0:
                    notional = qty * exec_price
                    fee = cost_model.commission(notional)
                    if notional + fee <= portfolio.cash:
                        portfolio.cash -= notional + fee
                        portfolio.position_qty = qty
                        portfolio.entry_price = exec_price
                        portfolio.entry_time = bar_time
                        portfolio.entry_costs = fee
            elif pending_action == "EXIT" and portfolio.position_qty > 0:
                exec_price = cost_model.apply_exit_slippage(open_price)
                notional = portfolio.position_qty * exec_price
                exit_fee = cost_model.commission(notional)
                gross_pnl = (exec_price - portfolio.entry_price) * portfolio.position_qty
                total_costs = portfolio.entry_costs + exit_fee
                net_pnl = gross_pnl - total_costs
                entry_notional = portfolio.entry_price * portfolio.position_qty
                ret_pct = (net_pnl / entry_notional) * 100.0 if entry_notional > 0 else 0.0

                portfolio.cash += notional - exit_fee
                trades.append(
                    {
                        "entry_time": portfolio.entry_time,
                        "exit_time": bar_time,
                        "side": "LONG",
                        "entry_price": round(portfolio.entry_price, 4),
                        "exit_price": round(exec_price, 4),
                        "quantity": portfolio.position_qty,
                        "gross_pnl": round(gross_pnl, 2),
                        "costs": round(total_costs, 2),
                        "net_pnl": round(net_pnl, 2),
                        "return_pct": round(ret_pct, 2),
                    }
                )
                portfolio.position_qty = 0
                portfolio.entry_price = 0.0
                portfolio.entry_time = ""
                portfolio.entry_costs = 0.0
            pending_action = None
            pending_exec_idx = None

        # Mark to market
        equity = portfolio.market_value(close_price)
        peak_equity = max(peak_equity, equity)
        drawdown_pct = ((peak_equity - equity) / peak_equity) * 100.0 if peak_equity > 0 else 0.0
        equity_curve.append(
            {
                "time": bar_time,
                "equity": round(equity, 2),
                "drawdown_pct": round(drawdown_pct, 2),
            }
        )

        # Evaluate strategy strictly up to current bar idx (no lookahead)
        if idx >= warmup_bars and idx + delay_bars < len(ind_df):
            slice_df = ind_df.iloc[: idx + 1]
            ctx = StrategyContext(
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                candles_with_indicators=slice_df,
                data_cutoff=row["candle_time"],
                latest_is_complete=True,
                parameters=merged_params,
            )
            # Bypass wall-clock staleness check for historical simulation by evaluating
            # indicator rules directly via reference_now matching bar cutoff
            res = _evaluate_historical_bar(strategy, ctx)
            if res == "BULLISH_SETUP" and portfolio.position_qty == 0 and pending_action is None:
                pending_action = "ENTER"
                pending_exec_idx = idx + delay_bars
            elif res == "BEARISH_SETUP" and portfolio.position_qty > 0 and pending_action is None:
                pending_action = "EXIT"
                pending_exec_idx = idx + delay_bars

    # Close open position at final bar close for complete accounting
    if portfolio.position_qty > 0 and len(ind_df) > 0:
        last_row = ind_df.iloc[-1]
        last_close = float(last_row["close"])
        exec_price = cost_model.apply_exit_slippage(last_close)
        notional = portfolio.position_qty * exec_price
        exit_fee = cost_model.commission(notional)
        gross_pnl = (exec_price - portfolio.entry_price) * portfolio.position_qty
        total_costs = portfolio.entry_costs + exit_fee
        net_pnl = gross_pnl - total_costs
        entry_notional = portfolio.entry_price * portfolio.position_qty
        ret_pct = (net_pnl / entry_notional) * 100.0 if entry_notional > 0 else 0.0
        portfolio.cash += notional - exit_fee
        trades.append(
            {
                "entry_time": portfolio.entry_time,
                "exit_time": last_row["candle_time"].isoformat(),
                "side": "LONG",
                "entry_price": round(portfolio.entry_price, 4),
                "exit_price": round(exec_price, 4),
                "quantity": portfolio.position_qty,
                "gross_pnl": round(gross_pnl, 2),
                "costs": round(total_costs, 2),
                "net_pnl": round(net_pnl, 2),
                "return_pct": round(ret_pct, 2),
            }
        )
        portfolio.position_qty = 0

    final_capital = portfolio.cash
    metrics = compute_backtest_metrics(
        initial_capital=initial_capital,
        final_capital=final_capital,
        equity_curve=equity_curve,
        trades=trades,
        timeframe=timeframe,
        transaction_cost_bps=transaction_cost_bps,
        slippage_bps=slippage_bps,
    )
    return {"metrics": metrics, "equity_curve": equity_curve, "trades": trades}


def _evaluate_historical_bar(strategy: TradingStrategy, ctx: StrategyContext) -> str:
    """Evaluate historical bar using bar time as wall-clock reference so old bars aren't stale."""
    from unittest.mock import patch

    from app.strategies import risk_rules

    orig = risk_rules.check_data_freshness_and_completeness

    def _hist_check(
        inner_ctx, min_candles=55, max_stale_days=5, max_stale_intraday_hours=72, **_kw
    ):
        return orig(
            inner_ctx,
            min_candles=min_candles,
            max_stale_days=max_stale_days,
            max_stale_intraday_hours=max_stale_intraday_hours,
            reference_now=inner_ctx.data_cutoff,
        )

    with (
        patch("app.strategies.trend_following.check_data_freshness_and_completeness", _hist_check),
        patch("app.strategies.momentum.check_data_freshness_and_completeness", _hist_check),
        patch("app.strategies.breakout.check_data_freshness_and_completeness", _hist_check),
    ):
        return strategy.evaluate(ctx).signal
