import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)


def mask_phone_number(phone: str | None) -> str | None:
    """Mask a mobile number showing only last 4 digits."""
    if not phone:
        return None
    digits = phone.strip()
    if len(digits) <= 4:
        return "****"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


async def verify_owner_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce optional single-owner bearer token when APP_ACCESS_TOKEN is configured."""
    if not settings.app_access_token:
        return
    expected = settings.app_access_token.get_secret_value()
    if not expected:
        return
    if credentials is None or not secrets.compare_digest(credentials.credentials, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing access token.",
        )
