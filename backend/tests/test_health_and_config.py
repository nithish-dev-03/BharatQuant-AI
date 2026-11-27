import pytest

from app.core.config import Settings
from app.core.logging import redact_sensitive_text
from app.core.security import mask_phone_number


def test_settings_defaults_are_safe() -> None:
    settings = Settings(_env_file=None)
    assert settings.sms_enabled is False
    assert settings.sms_provider == "mock"
    assert settings.market_data_provider == "mock"
    assert settings.timesfm_load_real_weights is False


def test_log_redaction_and_phone_masking() -> None:
    raw = "authkey=super_secret_12345 mobile=919876543210"
    redacted = redact_sensitive_text(raw)
    assert "super_secret_12345" not in redacted
    assert "9876543210" not in redacted
    assert mask_phone_number("+919876543210") == "*********3210"


@pytest.mark.asyncio
async def test_health_endpoint(api_client) -> None:
    resp = await api_client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "database_url" not in body
    assert "msg91_auth_key" not in body


@pytest.mark.asyncio
async def test_readiness_endpoint_reports_dependencies(api_client, monkeypatch) -> None:
    async def ok() -> bool:
        return True

    monkeypatch.setattr("app.api.v1.health.check_db_health", ok)
    monkeypatch.setattr("app.api.v1.health.check_redis_health", ok)
    resp = await api_client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"
