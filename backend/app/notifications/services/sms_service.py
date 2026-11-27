import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import mask_phone_number
from app.models import Alert, AlertDelivery
from app.notifications.base import SMSMessage, SMSProvider
from app.notifications.providers.mock import MockSMSProvider
from app.notifications.providers.msg91 import MSG91SMSProvider

logger = logging.getLogger(__name__)


def get_sms_provider(settings: Settings | None = None) -> SMSProvider:
    cfg = settings or get_settings()
    if cfg.sms_provider == "msg91":
        return MSG91SMSProvider(
            auth_key=cfg.msg91_auth_key.get_secret_value() if cfg.msg91_auth_key else None,
            sender_id=cfg.msg91_sender_id,
            dlt_template_id=cfg.msg91_dlt_template_id,
            base_url=cfg.msg91_base_url,
        )
    return MockSMSProvider()


class SMSDeliveryService:
    """Delivers queued alerts via configured SMS provider with audit tracking."""

    def __init__(
        self,
        provider: SMSProvider | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = provider or get_sms_provider(self.settings)

    async def dispatch_alert(
        self,
        session: AsyncSession,
        alert: Alert,
        variables: dict[str, str],
        sms_enabled_override: bool | None = None,
    ) -> AlertDelivery:
        enabled = (
            sms_enabled_override if sms_enabled_override is not None else self.settings.sms_enabled
        )
        now = datetime.now(UTC)

        if not enabled:
            delivery = AlertDelivery(
                alert_id=alert.id,
                channel="sms",
                provider=self.provider.provider_name,
                delivery_status="suppressed_disabled",
                attempts=0,
                last_attempt_at=now,
                error_message="SMS delivery disabled by configuration (SMS_ENABLED=false).",
            )
            alert.status = "logged_only"
            session.add(delivery)
            await session.commit()
            await session.refresh(delivery)
            return delivery

        recipient = (
            self.settings.sms_recipient.get_secret_value() if self.settings.sms_recipient else ""
        )
        logger.info(
            "Dispatching SMS alert_id=%s via %s to %s",
            alert.id,
            self.provider.provider_name,
            mask_phone_number(recipient) or "unset",
        )
        res = await self.provider.send_sms(
            SMSMessage(recipient=recipient, body=alert.message, variables=variables)
        )
        delivery = AlertDelivery(
            alert_id=alert.id,
            channel="sms",
            provider=res.provider,
            provider_message_id=res.provider_message_id,
            delivery_status=res.status,
            attempts=1,
            last_attempt_at=now,
            delivered_at=now if res.success else None,
            error_message=res.error_message,
        )
        alert.status = "sent" if res.success else "failed"
        session.add(delivery)
        await session.commit()
        await session.refresh(delivery)
        return delivery
