import hashlib
import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.market_data.base import (
    MarketDataProvider,
    NormalizedCandle,
    NormalizedInstrument,
    ProviderHealth,
)
from app.market_data.calendar import generate_session_timestamps

DEFAULT_INSTRUMENTS: list[tuple[str, str, str, str, str, float]] = [
    ("NIFTY 50", "NSE", "NIFTY 50 Index", "INDEX", "Benchmark Index", 24150.0),
    ("SENSEX", "BSE", "S&P BSE SENSEX Index", "INDEX", "Benchmark Index", 79650.0),
    ("RELIANCE", "NSE", "Reliance Industries Limited", "EQ", "Energy", 1295.0),
    ("TCS", "NSE", "Tata Consultancy Services Limited", "EQ", "IT Services", 4120.0),
    ("HDFCBANK", "NSE", "HDFC Bank Limited", "EQ", "Banking", 1745.0),
    ("INFY", "NSE", "Infosys Limited", "EQ", "IT Services", 1865.0),
    ("ICICIBANK", "NSE", "ICICI Bank Limited", "EQ", "Banking", 1285.0),
    ("SBIN", "NSE", "State Bank of India", "EQ", "Banking", 825.0),
    ("BHARTIARTL", "NSE", "Bharti Airtel Limited", "EQ", "Telecom", 1590.0),
    ("ITC", "NSE", "ITC Limited", "EQ", "FMCG", 478.0),
    ("LT", "NSE", "Larsen & Toubro Limited", "EQ", "Infrastructure", 3580.0),
    ("KOTAKBANK", "NSE", "Kotak Mahindra Bank Limited", "EQ", "Banking", 1765.0),
    ("AXISBANK", "NSE", "Axis Bank Limited", "EQ", "Banking", 1160.0),
    ("HINDUNILVR", "NSE", "Hindustan Unilever Limited", "EQ", "FMCG", 2495.0),
    ("BAJFINANCE", "NSE", "Bajaj Finance Limited", "EQ", "Financials", 6890.0),
    ("MARUTI", "NSE", "Maruti Suzuki India Limited", "EQ", "Automobile", 11420.0),
    ("SUNPHARMA", "NSE", "Sun Pharmaceutical Industries Limited", "EQ", "Pharma", 1810.0),
    ("TATAMOTORS", "NSE", "Tata Motors Limited", "EQ", "Automobile", 815.0),
    ("WIPRO", "NSE", "Wipro Limited", "EQ", "IT Services", 565.0),
    ("TITAN", "NSE", "Titan Company Limited", "EQ", "Consumer Discretionary", 3290.0),
]

_BASE_PRICES: dict[str, float] = {item[0]: item[5] for item in DEFAULT_INSTRUMENTS}
_TYPES: dict[str, str] = {item[0]: item[3] for item in DEFAULT_INSTRUMENTS}


def _symbol_seed(symbol: str) -> int:
    digest = hashlib.sha256(symbol.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


class MockMarketDataProvider(MarketDataProvider):
    """Deterministic, calendar-aligned mock provider for development and CI."""

    provider_name = "mock"

    def __init__(self, delay_seconds: int = 900) -> None:
        self.delay_seconds = delay_seconds

    async def get_instruments(self) -> list[NormalizedInstrument]:
        return [
            NormalizedInstrument(
                symbol=sym,
                exchange=exch,
                company_name=name,
                instrument_type=itype,
                sector=sector,
                is_active=True,
            )
            for sym, exch, name, itype, sector, _ in DEFAULT_INSTRUMENTS
        ]

    async def get_historical_candles(
        self,
        symbol: str,
        exchange: str,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[NormalizedCandle]:
        cutoff_end = min(end_time, datetime.now(UTC) - timedelta(seconds=self.delay_seconds))
        timestamps = generate_session_timestamps(start_time, cutoff_end, timeframe)
        if not timestamps:
            return []

        base = _BASE_PRICES.get(symbol.upper(), 1000.0)
        seed = _symbol_seed(symbol.upper())
        is_index = _TYPES.get(symbol.upper(), "EQ") == "INDEX"
        step_vol = 0.011 if timeframe == "1d" else 0.0028

        candles: list[NormalizedCandle] = []
        price = base * (0.94 + ((seed % 13) * 0.008))
        received_now = datetime.now(UTC)

        for idx, ts in enumerate(timestamps):
            phase = (idx + (seed % 97)) * 0.17
            trend = 0.00045 if (seed % 3 != 0) else -0.00015
            wave = math.sin(phase) * step_vol + math.cos(phase * 0.37) * (step_vol * 0.65)
            open_p = round(price, 2)
            close_p = round(max(10.0, open_p * (1.0 + trend + wave)), 2)
            spread = max(0.5, abs(close_p - open_p) + open_p * (step_vol * 0.45))
            high_p = round(max(open_p, close_p) + spread * 0.55, 2)
            low_p = round(max(5.0, min(open_p, close_p) - spread * 0.45), 2)

            base_volume = 0 if is_index else (450_000 + (seed % 500_000))
            if timeframe == "15m" and not is_index:
                base_volume = max(12_000, base_volume // 24)
            vol = int(base_volume * (0.75 + 0.55 * abs(math.sin(phase * 0.7))))

            candles.append(
                NormalizedCandle(
                    symbol=symbol,
                    exchange=exchange,
                    timeframe=timeframe,
                    candle_time=ts,
                    received_at=received_now,
                    open=Decimal(f"{open_p:.4f}"),
                    high=Decimal(f"{high_p:.4f}"),
                    low=Decimal(f"{low_p:.4f}"),
                    close=Decimal(f"{close_p:.4f}"),
                    volume=vol,
                    provider=self.provider_name,
                    is_complete=True,
                    delay_seconds=self.delay_seconds,
                )
            )
            price = close_p

        return candles

    async def get_latest_candle(
        self,
        symbol: str,
        exchange: str,
        timeframe: str,
    ) -> NormalizedCandle | None:
        end_time = datetime.now(UTC)
        start_time = end_time - timedelta(days=10 if timeframe == "1d" else 5)
        candles = await self.get_historical_candles(
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            start_time=start_time,
            end_time=end_time,
        )
        return candles[-1] if candles else None

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider=self.provider_name,
            healthy=True,
            data_mode="delayed-mock",
            delay_seconds=self.delay_seconds,
            message="Deterministic mock market data provider active (development/CI mode).",
        )
