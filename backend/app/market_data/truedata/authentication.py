from datetime import UTC, datetime, timedelta

import httpx

from app.core.exceptions import ExternalProviderError


class TrueDataAuthClient:
    """Manages TrueData OAuth/token retrieval without exposing credentials."""

    def __init__(
        self,
        auth_url: str,
        username: str | None,
        password: str | None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.auth_url = auth_url
        self.username = username
        self.password = password
        self.timeout_seconds = timeout_seconds
        self._access_token: str | None = None
        self._expires_at: datetime | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self.username and self.password)

    async def get_access_token(self, client: httpx.AsyncClient) -> str:
        if not self.is_configured:
            raise ExternalProviderError(
                "TrueData credentials are not configured. Set TRUEDATA_USERNAME and "
                "TRUEDATA_PASSWORD in .env, or use MARKET_DATA_PROVIDER=mock."
            )
        now = datetime.now(UTC)
        if self._access_token and self._expires_at and now < self._expires_at:
            return self._access_token

        resp = await client.post(
            self.auth_url,
            data={
                "username": self.username,
                "password": self.password,
                "grant_type": "password",
            },
            timeout=self.timeout_seconds,
        )
        if resp.status_code >= 400:
            raise ExternalProviderError(
                f"TrueData authentication failed with status {resp.status_code}."
            )
        payload = resp.json()
        token = payload.get("access_token")
        if not token:
            raise ExternalProviderError("TrueData authentication response missing access_token.")
        expires_in = int(payload.get("expires_in", 3600))
        self._access_token = token
        self._expires_at = now + timedelta(seconds=max(60, expires_in - 60))
        return token
