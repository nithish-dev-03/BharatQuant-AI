from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InstrumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    exchange: str
    company_name: str
    instrument_type: str
    sector: str | None
    is_active: bool


class InstrumentListOut(BaseModel):
    items: list[InstrumentOut]
    total: int
    limit: int
    offset: int


class WatchlistCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=255)


class WatchlistItemCreateIn(BaseModel):
    watchlist_id: int | None = None
    symbol: str = Field(min_length=1, max_length=32)


class WatchlistItemOut(BaseModel):
    item_id: int
    instrument_id: int
    symbol: str
    exchange: str
    company_name: str
    instrument_type: str
    sector: str | None
    latest_close: float | None
    change_pct: float | None
    candle_time: datetime | None
    delay_seconds: int | None
    latest_signal: str | None
    latest_trend: str | None


class WatchlistOut(BaseModel):
    id: int
    name: str
    description: str | None
    items: list[WatchlistItemOut]


class CandleOut(BaseModel):
    candle_time: datetime
    received_at: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    provider: str
    is_complete: bool
    delay_seconds: int
    ema_20: float | None = None
    ema_50: float | None = None
    rsi_14: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_hist: float | None = None
    atr_14: float | None = None
    volume_sma_20: float | None = None


class CandleSeriesOut(BaseModel):
    symbol: str
    exchange: str
    timeframe: str
    is_delayed: bool
    delay_minutes: int
    provider: str
    items: list[CandleOut]


class LatestQuoteOut(BaseModel):
    symbol: str
    exchange: str
    company_name: str
    instrument_type: str
    timeframe: str
    candle_time: datetime
    received_at: datetime
    close: float
    open: float
    high: float
    low: float
    volume: int
    change: float
    change_pct: float
    provider: str
    delay_seconds: int
    is_delayed: bool
    is_mock_data: bool


class MarketStatusOut(BaseModel):
    exchange: str
    is_open: bool
    session_label: str
    current_ist: str
    next_open_ist: str | None
    is_holiday: bool
    holiday_name: str | None
    data_mode: str
    delay_minutes: int
    provider: str
    provider_healthy: bool
