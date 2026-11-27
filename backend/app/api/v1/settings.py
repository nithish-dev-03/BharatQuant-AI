from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.security import mask_phone_number, verify_owner_access
from app.models import AppSetting

router = APIRouter(prefix="/settings", tags=["settings"])

PREFS_KEY = "user_preferences"


class SettingsOut(BaseModel):
    theme: Literal["dark", "light"] = "dark"
    market_data_provider: str
    market_data_delay_minutes: int
    refresh_interval_seconds: int = 60
    daily_forecast_horizons: list[int] = [1, 3, 5]
    intraday_forecast_horizons: list[int] = [1, 2, 4]
    sms_enabled: bool
    sms_provider: str
    sms_recipient_masked: str | None
    sms_cooldown_minutes: int
    has_truedata_credentials: bool
    has_msg91_credentials: bool


class SettingsPatchIn(BaseModel):
    theme: Literal["dark", "light"] | None = None
    refresh_interval_seconds: int | None = Field(default=None, ge=15, le=3600)
    sms_enabled: bool | None = None
    sms_cooldown_minutes: int | None = Field(default=None, ge=5, le=1440)


async def _get_prefs(session: AsyncSession) -> dict:
    row = (
        await session.execute(select(AppSetting).where(AppSetting.key == PREFS_KEY))
    ).scalar_one_or_none()
    return dict(row.value) if row else {}


def _build_settings_out(prefs: dict) -> SettingsOut:
    cfg = get_settings()
    recipient_val = cfg.sms_recipient.get_secret_value() if cfg.sms_recipient else None
    return SettingsOut(
        theme=prefs.get("theme", "dark"),
        market_data_provider=cfg.market_data_provider,
        market_data_delay_minutes=cfg.market_data_delay_minutes,
        refresh_interval_seconds=int(prefs.get("refresh_interval_seconds", 60)),
        daily_forecast_horizons=[1, 3, 5],
        intraday_forecast_horizons=[1, 2, 4],
        sms_enabled=bool(prefs.get("sms_enabled", cfg.sms_enabled)),
        sms_provider=cfg.sms_provider,
        sms_recipient_masked=mask_phone_number(recipient_val),
        sms_cooldown_minutes=int(prefs.get("sms_cooldown_minutes", cfg.sms_cooldown_minutes)),
        has_truedata_credentials=bool(cfg.truedata_username and cfg.truedata_password),
        has_msg91_credentials=bool(
            cfg.msg91_auth_key and cfg.msg91_sender_id and cfg.msg91_dlt_template_id
        ),
    )


@router.get("", response_model=SettingsOut)
async def get_app_settings(session: AsyncSession = Depends(get_db_session)) -> SettingsOut:
    prefs = await _get_prefs(session)
    return _build_settings_out(prefs)


@router.patch("", response_model=SettingsOut)
async def patch_app_settings(
    payload: SettingsPatchIn,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> SettingsOut:
    row = (
        await session.execute(select(AppSetting).where(AppSetting.key == PREFS_KEY))
    ).scalar_one_or_none()
    prefs = dict(row.value) if row else {}
    updates = payload.model_dump(exclude_none=True)
    prefs.update(updates)

    if row is None:
        row = AppSetting(key=PREFS_KEY, value=prefs)
        session.add(row)
    else:
        row.value = prefs
    await session.commit()
    return _build_settings_out(prefs)
