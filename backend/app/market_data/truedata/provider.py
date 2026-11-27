from datetime import datetime, timedelta

from app.core.exceptions import ExternalProviderError
from app.market_data.base import (
    MarketDataProvider,
    NormalizedCandle,
    NormalizedInstrument,
    ProviderHealth,
)
from app.market_data.calendar import to_ist
from app.market_data.mock_provider import DEFAULT_INSTRUMENTS
from app.market_data.truedata.authentication import TrueDataAuthClient
from app.market_data.truedata.client import TrueDataHttpClient
from app.market_data.truedata.mapper import map_truedata_bars

_INTERVAL_MAP = {
    "1d": "EOD",
    "15m": "15min",
}


class TrueDataProvider(MarketDataProvider):
    """TrueData licensed market data adapter (delayed REST historical mode)."""

    provider_name = "truedata"

    def __init__(
        self,
        rest_base_url: str,
        auth_url: str,
        username: str | None,
        password: str | None,
        timeout_seconds: float = 20.0,
        delay_seconds: int = 900,
    ) -> None:
        self.delay_seconds = delay_seconds
        self.auth_client = TrueDataAuthClient(
            auth_url=auth_url,
            username=username,
            password=password,
            timeout_seconds=timeout_seconds,
        )
        self.http_client = TrueDataHttpClient(
            base_url=rest_base_url,
            auth_client=self.auth_client,
            timeout_seconds=timeout_seconds,
        )

    async def get_historical_candles(
        self,
        symbol: str,
        exchange: str,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[NormalizedCandle]:
        interval = _INTERVAL_MAP.get(timeframe)
        if not interval:
            raise ValueError(f"Unsupported timeframe for TrueData: {timeframe}")

        start_ist = to_ist(start_time).strftime("%y%m%dT%H:%M:%S")
        end_ist = to_ist(end_time).strftime("%y%m%dT%H:%M:%S")
        records = await self.http_client.get_bars(
            symbol=symbol,
            interval=interval,
            start_ist_str=start_ist,
            end_ist_str=end_ist,
        )
        return map_truedata_bars(
            records=records,
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            delay_seconds=self.delay_seconds,
        )

    async def get_latest_candle(
        self,
        symbol: str,
        exchange: str,
        timeframe: str,
    ) -> NormalizedCandle | None:
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=5)
        candles = await self.get_historical_candles(
            symbol, exchange, timeframe, start_time, end_time
        )
        return candles[-1] if candles else None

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

    async def health_check(self) -> ProviderHealth:
        if not self.auth_client.is_configured:
            return ProviderHealth(
                provider=self.provider_name,
                healthy=False,
                data_mode="delayed-truedata",
                delay_seconds=self.delay_seconds,
                message=(
                    "TrueData credentials missing "
                    "(configure TRUEDATA_USERNAME / TRUEDATA_PASSWORD)."
                ),
            )
        try:
            await self.auth_client.get_access_token(self.http_client._get_client())
            return ProviderHealth(
                provider=self.provider_name,
                healthy=True,
                data_mode="delayed-truedata",
                delay_seconds=self.delay_seconds,
                message="TrueData token authenticated.",
            )
        except ExternalProviderError as exc:
            return ProviderHealth(
                provider=self.provider_name,
                healthy=False,
                data_mode="delayed-truedata",
                delay_seconds=self.delay_seconds,
                message=str(exc),
            )
