from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class NormalizedInstrument(BaseModel):
    symbol: str
    exchange: str
    company_name: str
    instrument_type: str = "EQ"
    sector: str | None = None
    is_active: bool = True


class NormalizedCandle(BaseModel):
    symbol: str
    exchange: str
    timeframe: str
    candle_time: datetime
    received_at: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int = Field(ge=0)
    provider: str
    is_complete: bool = True
    delay_seconds: int = 900


class ProviderHealth(BaseModel):
    provider: str
    healthy: bool
    data_mode: str
    delay_seconds: int
    message: str


class MarketDataProvider(ABC):
    """Abstract interface for licensed Indian market data providers."""

    provider_name: str

    @abstractmethod
    async def get_historical_candles(
        self,
        symbol: str,
        exchange: str,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[NormalizedCandle]:
        """Fetch historical OHLCV candles in UTC for a trading instrument."""

    @abstractmethod
    async def get_latest_candle(
        self,
        symbol: str,
        exchange: str,
        timeframe: str,
    ) -> NormalizedCandle | None:
        """Fetch the latest available delayed candle."""

    @abstractmethod
    async def get_instruments(self) -> list[NormalizedInstrument]:
        """Return supported index and equity instruments."""

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Verify provider connectivity and token readiness."""
