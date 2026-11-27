from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StrategyDefinitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str
    version: str
    parameters: dict[str, float | int | bool | str]
    enabled: bool


class StrategySignalOut(BaseModel):
    id: int
    symbol: str
    exchange: str
    strategy_code: str
    strategy_name: str
    strategy_version: str
    timeframe: str
    signal: str
    trend: str
    risk_level: str
    reasons: list[str]
    indicator_snapshot: dict[str, float | None]
    forecast_direction: str | None
    generated_at: datetime
    data_cutoff: datetime
    is_delayed: bool = True


class EvaluateSignalsIn(BaseModel):
    symbol: str | None = None
    timeframe: str = "1d"
