from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SMSMessage:
    recipient: str
    body: str
    variables: dict[str, str]


@dataclass(frozen=True)
class SMSDeliveryResult:
    provider: str
    success: bool
    provider_message_id: str | None
    status: str
    error_message: str | None = None


class SMSProvider(ABC):
    """Abstract interface for SMS delivery providers."""

    provider_name: str

    @abstractmethod
    async def send_sms(self, message: SMSMessage) -> SMSDeliveryResult:
        """Send an SMS alert and return delivery tracking metadata."""
