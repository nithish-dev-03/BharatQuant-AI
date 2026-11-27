from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

import pandas as pd

SignalType = Literal[
    "BULLISH_SETUP",
    "BEARISH_SETUP",
    "NEUTRAL",
    "INSUFFICIENT_DATA",
    "STALE_DATA",
]
TrendType = Literal["BULLISH", "BEARISH", "SIDEWAYS", "UNKNOWN"]
RiskLevelType = Literal["LOW", "MODERATE", "HIGH", "BLOCKED"]


@dataclass(frozen=True)
class StrategyContext:
    symbol: str
    exchange: str
    timeframe: str
    candles_with_indicators: pd.DataFrame
    data_cutoff: datetime
    latest_is_complete: bool = True
    forecast_direction: str | None = None
    parameters: dict[str, float | int | bool | str] = field(default_factory=dict)


@dataclass(frozen=True)
class StrategyEvaluationResult:
    strategy_code: str
    strategy_version: str
    signal: SignalType
    trend: TrendType
    risk_level: RiskLevelType
    reasons: list[str]
    indicator_snapshot: dict[str, float | None]
    forecast_direction: str | None
    data_cutoff: datetime


class TradingStrategy(ABC):
    code: str
    name: str
    description: str
    version: str
    default_parameters: dict[str, float | int | bool | str]

    @abstractmethod
    def evaluate(self, ctx: StrategyContext) -> StrategyEvaluationResult:
        """Evaluate rule-based setup on validated OHLCV + indicator history."""
