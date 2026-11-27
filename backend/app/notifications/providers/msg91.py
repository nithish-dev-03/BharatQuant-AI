import httpx

from app.notifications.base import SMSDeliveryResult, SMSMessage, SMSProvider


class MSG91SMSProvider(SMSProvider):
    """MSG91 v5 Flow API adapter supporting Indian DLT templates.

    Requires DLT-approved template_id (Flow ID), 6-char Sender ID, and authkey.
    See docs/PROVIDERS.md for onboarding details.
    """

    provider_name = "msg91"

    def __init__(
        self,
        auth_key: str | None,
        sender_id: str | None,
        dlt_template_id: str | None,
        base_url: str = "https://control.msg91.com/api/v5/flow/",
        timeout_seconds: float = 15.0,
    ) -> None:
        self.auth_key = auth_key
        self.sender_id = sender_id
        self.dlt_template_id = dlt_template_id
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds

    async def send_sms(self, message: SMSMessage) -> SMSDeliveryResult:
        if not (self.auth_key and self.sender_id and self.dlt_template_id and message.recipient):
            return SMSDeliveryResult(
                provider=self.provider_name,
                success=False,
                provider_message_id=None,
                status="failed",
                error_message="MSG91 configuration or recipient missing.",
            )

        clean_mobile = message.recipient.lstrip("+").strip()
        payload = {
            "template_id": self.dlt_template_id,
            "sender": self.sender_id,
            "short_url": "0",
            "recipients": [
                {
                    "mobiles": clean_mobile,
                    **message.variables,
                }
            ],
        }
        headers = {
            "authkey": self.auth_key,
            "content-type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(self.base_url, json=payload, headers=headers)
            data = resp.json() if resp.content else {}
            if resp.status_code < 400 and data.get("type") != "error":
                return SMSDeliveryResult(
                    provider=self.provider_name,
                    success=True,
                    provider_message_id=str(data.get("message") or data.get("request_id") or ""),
                    status="sent",
                )
            return SMSDeliveryResult(
                provider=self.provider_name,
                success=False,
                provider_message_id=None,
                status="failed",
                error_message=f"MSG91 error ({resp.status_code}): {data.get('message', 'unknown')}",
            )
        except Exception as exc:
            return SMSDeliveryResult(
                provider=self.provider_name,
                success=False,
                provider_message_id=None,
                status="failed",
                error_message=str(exc),
            )
