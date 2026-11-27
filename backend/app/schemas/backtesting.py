from datetime import datetime

from pydantic import BaseModel, Field


class BacktestRunRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    strategy_code: str = Field(min_length=1, max_length=64)
    timeframe: str = Field(default="1d", pattern="^(1d|15m)$")
    start_date: datetime | None = None
    end_date: datetime | None = None
    initial_capital: float = Field(default=100_000.0, ge=10_000.0, le=100_000_000.0)
    transaction_cost_bps: float = Field(default=10.0, ge=0.0, le=200.0)
    slippage_bps: float = Field(default=5.0, ge=0.0, le=200.0)
    strategy_parameters: dict[str, float | int | bool | str] | None = None


class BacktestRunOut(BaseModel):
    id: int
    symbol: str
    strategy_code: str
    strategy_name: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    configuration: dict
    metrics: dict | None = None
    equity_curve: list[dict] | None = None
    trades: list[dict] | None = None
    status: str
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    disclaimer: str = (
        "Historical backtests are simulations with assumed costs and delayed data; "
        "past results do not guarantee future returns."
    )
