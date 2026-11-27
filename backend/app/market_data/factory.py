from app.core.config import Settings, get_settings
from app.market_data.base import MarketDataProvider
from app.market_data.mock_provider import MockMarketDataProvider
from app.market_data.truedata.provider import TrueDataProvider


def get_market_data_provider(settings: Settings | None = None) -> MarketDataProvider:
    cfg = settings or get_settings()
    delay_seconds = cfg.market_data_delay_minutes * 60
    if cfg.market_data_provider == "truedata":
        return TrueDataProvider(
            rest_base_url=cfg.truedata_rest_base_url,
            auth_url=cfg.truedata_auth_url,
            username=cfg.truedata_username,
            password=cfg.truedata_password.get_secret_value() if cfg.truedata_password else None,
            timeout_seconds=cfg.truedata_request_timeout_seconds,
            delay_seconds=delay_seconds,
        )
    return MockMarketDataProvider(delay_seconds=delay_seconds)
