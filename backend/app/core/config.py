from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_env: Literal["development", "testing", "production"] = "development"
    app_name: str = "Indian Market AI Trading Assistant"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    app_access_token: SecretStr | None = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_request_body_bytes: int = 2_097_152  # 2 MiB

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://market_ai:market_ai_dev_password@localhost:5433/market_ai"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_echo: bool = False

    # Redis & ARQ
    redis_url: str = "redis://localhost:6379/0"

    # Market Data
    market_data_provider: Literal["mock", "truedata"] = "mock"
    market_data_delay_minutes: int = 15
    truedata_username: str | None = None
    truedata_password: SecretStr | None = None
    truedata_rest_base_url: str = "https://history.truedata.in"
    truedata_auth_url: str = "https://auth.truedata.in/token"
    truedata_request_timeout_seconds: float = 20.0

    # TimesFM 2.5 Forecasting
    timesfm_model_id: str = "google/timesfm-2.5-200m-pytorch"
    timesfm_load_real_weights: bool = False
    timesfm_device: Literal["auto", "cpu", "cuda"] = "auto"
    timesfm_batch_size: int = 16
    timesfm_daily_max_context: int = 512
    timesfm_daily_max_horizon: int = 128
    timesfm_intraday_max_context: int = 512
    timesfm_intraday_max_horizon: int = 128

    # SMS Notifications (disabled by default)
    sms_provider: Literal["mock", "msg91"] = "mock"
    sms_enabled: bool = False
    sms_recipient: SecretStr | None = None
    sms_cooldown_minutes: int = 120
    msg91_auth_key: SecretStr | None = None
    msg91_sender_id: str | None = None
    msg91_dlt_template_id: str | None = None
    msg91_base_url: str = "https://control.msg91.com/api/v5/flow/"

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.cors_origins:
            return []
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def validate_startup(self) -> None:
        """Verify critical environment invariants on startup."""
        if self.app_env == "production":
            if self.market_data_provider == "truedata" and (
                not self.truedata_username or not self.truedata_password
            ):
                raise ValueError(
                    "TrueData credentials are required when "
                    "MARKET_DATA_PROVIDER=truedata in production"
                )
            if (
                self.sms_enabled
                and self.sms_provider == "msg91"
                and (
                    not self.msg91_auth_key
                    or not self.msg91_sender_id
                    or not self.msg91_dlt_template_id
                    or not self.sms_recipient
                )
            ):
                raise ValueError(
                    "MSG91 auth key, sender ID, DLT template ID, and SMS recipient "
                    "are required when SMS is enabled"
                )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
