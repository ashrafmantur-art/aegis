"""
app/core/rate_limit.py
========================
Rate limiting via slowapi (a Starlette/FastAPI wrapper around the `limits`
library), backed by the same Redis instance already used for Celery --
no extra infrastructure.

Keyed per-user when a valid JWT is present (so one abusive account can't
hide behind a shared office/VPN IP), falling back to remote address for
unauthenticated endpoints (register/login, where there's no user yet).

Disabled cleanly via RATE_LIMIT_ENABLED=false (e.g. for local dev or
running the test suite) -- app/main.py only registers the exception
handler, and every call site's `@limiter.limit(...)` becomes a no-op via
slowapi's own `enabled` flag rather than needing to be conditionally
wrapped everywhere it's used.
"""

from __future__ import annotations

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.security import decode_access_token


def _rate_limit_key(request: Request) -> str:
    """Per-user key when the request carries a valid bearer token, else per-IP.

    Deliberately duplicates JWT decoding (rather than depending on
    get_current_user) because slowapi's key function runs before FastAPI's
    normal dependency injection, outside the request lifecycle we can
    hook into -- and a rate limiter must never itself raise on a bad/
    missing token, only fall back.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        payload = decode_access_token(auth_header.removeprefix("Bearer ").strip())
        if payload and "sub" in payload:
            return f"user:{payload['sub']}"
    return f"ip:{get_remote_address(request)}"


limiter = Limiter(
    key_func=_rate_limit_key,
    storage_uri=settings.REDIS_URL,
    default_limits=[settings.RATE_LIMIT_DEFAULT],
    enabled=settings.RATE_LIMIT_ENABLED,
    headers_enabled=True,  # adds X-RateLimit-* response headers
    # A Redis outage/misconfiguration must never turn into a 500 on every
    # rate-limited route (upload, login, register) -- rate limiting is a
    # protection layer, not core functionality. swallow_errors logs the
    # storage error (still visible in `docker compose logs backend`) and
    # lets the request through instead of raising; in_memory_fallback_*
    # keeps *some* limiting active (per-process, not distributed) for the
    # duration of the outage rather than going fully open.
    swallow_errors=True,
    in_memory_fallback_enabled=True,
    in_memory_fallback=[settings.RATE_LIMIT_DEFAULT],
)
