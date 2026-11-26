import os
from typing import Any, Optional
from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request
from app.core.config import settings


def get_presentation_safe_key(request: Request) -> str:
    """
    Key function for slowapi rate limiting.
    Resolves client identity to prevent NAT/shared-IP cross-throttling during live presentations:
    1. If an Authorization: Bearer token is provided, uses a signature of the token.
       This isolates rate-limit buckets per user even when 50-60 users share the same Wi-Fi / NAT IP.
    2. If an X-Client-ID header is provided, factors it in.
    3. Falls back to remote IP for unauthenticated requests.
    """
    auth_header = request.headers.get("authorization") or request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if len(token) > 16:
            return f"auth:{token[-16:]}"
        return f"auth:{token}"

    client_id = request.headers.get("x-client-id") or request.headers.get("X-Client-ID")
    if client_id:
        return f"client:{client_id}"

    return get_remote_address(request)


def is_rate_limiting_enabled() -> bool:
    """
    Returns True if rate limiting should be enforced for incoming requests.
    Automatically disabled during pytest runs or when PRESENTATION_MODE is enabled.
    """
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    if not settings.RATE_LIMIT_ENABLED or getattr(settings, "PRESENTATION_MODE", False):
        return False
    env = (settings.APP_ENV or "").strip().lower()
    if env in ("test", "testing"):
        return False
    return True


class DynamicLimiter(Limiter):
    """
    Subclass of SlowAPI Limiter that dynamically queries is_rate_limiting_enabled()
    on each request. This prevents test suites from being throttled and avoids
    the SlowAPI view_rate_limit state attribute error during testing.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._override_enabled: Optional[bool] = None

    @property
    def enabled(self) -> bool:
        if self._override_enabled is not None:
            return self._override_enabled
        return is_rate_limiting_enabled()

    @enabled.setter
    def enabled(self, value: Optional[bool]) -> None:
        self._override_enabled = value


limiter = DynamicLimiter(
    key_func=get_presentation_safe_key,
    default_limits=[settings.RATE_LIMIT_DEFAULT],
)
