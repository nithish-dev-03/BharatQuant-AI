import asyncio

import httpx

from app.core.exceptions import ExternalProviderError
from app.market_data.truedata.authentication import TrueDataAuthClient


class TrueDataHttpClient:
    """Async HTTP client for TrueData REST historical bars with retry & rate-limit backoff."""

    def __init__(
        self,
        base_url: str,
        auth_client: TrueDataAuthClient,
        timeout_seconds: float = 20.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.auth_client = auth_client
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout_seconds)
        return self._client

    async def get_bars(
        self,
        symbol: str,
        interval: str,
        start_ist_str: str,
        end_ist_str: str,
    ) -> list[dict]:
        """Request historical bars from TrueData REST endpoint.

        NOTE: Exact path & query parameters (`getbars`, `symbol`, `from`, `to`, `interval`,
        `response=json`) must be verified against your licensed TrueData Historical API docs.
        """
        client = self._get_client()
        token = await self.auth_client.get_access_token(client)
        headers = {"Authorization": f"Bearer {token}"}
        params = {
            "symbol": symbol,
            "from": start_ist_str,
            "to": end_ist_str,
            "interval": interval,
            "response": "json",
        }
        url = f"{self.base_url}/getbars"

        for attempt in range(self.max_retries):
            try:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 429 or resp.status_code >= 500:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                if resp.status_code >= 400:
                    raise ExternalProviderError(
                        f"TrueData historical request failed ({resp.status_code})."
                    )
                data = resp.json()
                if isinstance(data, dict) and "Records" in data:
                    return list(data["Records"])
                if isinstance(data, list):
                    return data
                return []
            except httpx.HTTPError as exc:
                if attempt == self.max_retries - 1:
                    raise ExternalProviderError(f"TrueData HTTP error: {exc}") from exc
                await asyncio.sleep(0.5 * (2**attempt))

        raise ExternalProviderError("TrueData historical request exhausted retries.")

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
