import uuid

from app.notifications.base import SMSDeliveryResult, SMSMessage, SMSProvider


class MockSMSProvider(SMSProvider):
    """Deterministic local mock SMS provider for development and CI."""

    provider_name = "mock"

    async def send_sms(self, message: SMSMessage) -> SMSDeliveryResult:
        return SMSDeliveryResult(
            provider=self.provider_name,
            success=True,
            provider_message_id=f"mock-{uuid.uuid4().hex[:12]}",
            status="delivered_mock",
        )
