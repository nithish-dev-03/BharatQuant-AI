from datetime import UTC, datetime

import pytest

from app.core.config import Settings
from app.models import Instrument, StrategyDefinition, StrategySignal
from app.notifications.base import SMSMessage
from app.notifications.providers.mock import MockSMSProvider
from app.notifications.providers.msg91 import MSG91SMSProvider
from app.notifications.services.alert_service import AlertService
from app.notifications.services.sms_service import SMSDeliveryService
from app.notifications.templates.alert_templates import format_signal_sms


def test_sms_template_and_msg91_missing_config() -> None:
    body, variables = format_signal_sms(
        symbol="NIFTY 50",
        signal="BULLISH_SETUP",
        timeframe="15m",
        rsi=56.4,
        trend="BULLISH",
        forecast_direction="UPWARD",
    )
    assert "NIFTY 50" in body
    assert "Data: Delayed" in body
    assert variables["VAR1"] == "NIFTY 50"


@pytest.mark.asyncio
async def test_msg91_fails_cleanly_without_credentials() -> None:
    provider = MSG91SMSProvider(auth_key=None, sender_id=None, dlt_template_id=None)
    res = await provider.send_sms(SMSMessage(recipient="919999999999", body="hi", variables={}))
    assert res.success is False
    assert res.status == "failed"


@pytest.mark.asyncio
async def test_alert_deduplication_and_disabled_sms_safety(test_db_session, monkeypatch) -> None:
    inst = Instrument(
        symbol="RELIANCE",
        exchange="NSE",
        company_name="Reliance Industries",
        instrument_type="EQ",
        is_active=True,
    )
    strat = StrategyDefinition(
        code="trend_following",
        name="Trend",
        description="Desc",
        version="1.0.0",
        parameters={},
        enabled=True,
    )
    test_db_session.add_all([inst, strat])
    await test_db_session.commit()
    await test_db_session.refresh(inst)
    await test_db_session.refresh(strat)

    sig1 = StrategySignal(
        instrument_id=inst.id,
        strategy_id=strat.id,
        timeframe="1d",
        signal="BULLISH_SETUP",
        trend="BULLISH",
        risk_level="LOW",
        reasons=["EMA alignment"],
        indicator_snapshot={"rsi_14": 58.2},
        forecast_direction="UPWARD",
        data_cutoff=datetime.now(UTC),
        strategy_version="1.0.0",
    )
    sig2 = StrategySignal(
        instrument_id=inst.id,
        strategy_id=strat.id,
        timeframe="1d",
        signal="BULLISH_SETUP",
        trend="BULLISH",
        risk_level="LOW",
        reasons=["Still bullish"],
        indicator_snapshot={"rsi_14": 59.0},
        forecast_direction="UPWARD",
        data_cutoff=datetime.now(UTC),
        strategy_version="1.0.0",
    )
    test_db_session.add_all([sig1, sig2])
    await test_db_session.commit()
    await test_db_session.refresh(sig1)
    await test_db_session.refresh(sig2)

    def fail_redis():
        raise ConnectionError("Redis offline")

    monkeypatch.setattr("app.notifications.services.alert_service.get_redis_client", fail_redis)

    cfg = Settings(_env_file=None, sms_enabled=False, sms_provider="mock")
    sms_svc = SMSDeliveryService(provider=MockSMSProvider(), settings=cfg)
    alert_svc = AlertService(sms_service=sms_svc, settings=cfg)

    alert1 = await alert_svc.process_signal_for_alert(test_db_session, sig1, inst, strat)
    assert alert1 is not None
    assert alert1.status == "logged_only"

    # Second identical consecutive signal must be deduplicated
    alert2 = await alert_svc.process_signal_for_alert(test_db_session, sig2, inst, strat)
    assert alert2 is None


@pytest.mark.asyncio
async def test_alerts_and_settings_endpoints(api_client) -> None:
    alerts_resp = await api_client.get("/api/v1/alerts")
    assert alerts_resp.status_code == 200

    settings_resp = await api_client.get("/api/v1/settings")
    assert settings_resp.status_code == 200
    body = settings_resp.json()
    assert body["sms_enabled"] is False
    assert "msg91_auth_key" not in body

    patch_resp = await api_client.patch(
        "/api/v1/settings",
        json={"theme": "light", "refresh_interval_seconds": 90},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["theme"] == "light"
    assert patch_resp.json()["refresh_interval_seconds"] == 90
