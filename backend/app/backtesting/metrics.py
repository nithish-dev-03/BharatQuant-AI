import math

import numpy as np


def compute_backtest_metrics(
    initial_capital: float,
    final_capital: float,
    equity_curve: list[dict],
    trades: list[dict],
    timeframe: str,
    transaction_cost_bps: float,
    slippage_bps: float,
) -> dict:
    total_return_pct = ((final_capital - initial_capital) / initial_capital) * 100.0
    num_trades = len(trades)

    if num_trades > 0:
        wins = [t for t in trades if t["net_pnl"] > 0]
        losses = [t for t in trades if t["net_pnl"] < 0]
        win_rate_pct = (len(wins) / num_trades) * 100.0
        gross_profit = sum(t["net_pnl"] for t in wins)
        gross_loss = abs(sum(t["net_pnl"] for t in losses))
        profit_factor = round(gross_profit / gross_loss, 3) if gross_loss > 0 else None
        avg_trade_return_pct = sum(t["return_pct"] for t in trades) / num_trades
    else:
        win_rate_pct = 0.0
        profit_factor = None
        avg_trade_return_pct = 0.0

    max_dd = max((pt["drawdown_pct"] for pt in equity_curve), default=0.0)

    sharpe_ratio: float | None = None
    if len(equity_curve) > 5:
        eq = np.array([pt["equity"] for pt in equity_curve], dtype=float)
        rets = np.diff(eq) / np.where(eq[:-1] > 0, eq[:-1], 1.0)
        std = float(np.std(rets))
        if std > 1e-12:
            periods_per_year = 252.0 if timeframe == "1d" else 252.0 * 25.0
            sharpe_ratio = round(float(np.mean(rets) / std) * math.sqrt(periods_per_year), 3)

    return {
        "total_return_pct": round(total_return_pct, 2),
        "win_rate_pct": round(win_rate_pct, 2),
        "profit_factor": profit_factor,
        "max_drawdown_pct": round(max_dd, 2),
        "sharpe_ratio": sharpe_ratio,
        "avg_trade_return_pct": round(avg_trade_return_pct, 2),
        "num_trades": num_trades,
        "transaction_cost_bps": transaction_cost_bps,
        "slippage_bps": slippage_bps,
        "initial_capital": round(initial_capital, 2),
        "final_capital": round(final_capital, 2),
    }
