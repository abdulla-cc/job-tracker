"""Request rate limits (slowapi).

Counters live in this process's memory. That is fine for a single API
instance, but they reset on restart and are not shared if the API is scaled
to several instances. At that point RATE_LIMIT_STORAGE_URI at Redis.
"""
import os
from typing import Optional

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from auth_utils import COOKIE_NAME, decode_access_token


def key_by_user_or_ip(request: Request) -> str:
    """Limit signed-in callers per account, everyone else per IP address."""
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else request.cookies.get(COOKIE_NAME)
    user_id: Optional[int] = decode_access_token(token) if token else None
    if user_id is not None:
        return f"user:{user_id}"
    return get_remote_address(request)


limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=os.getenv("RATE_LIMIT_STORAGE_URI", "memory://"),
    enabled=os.getenv("RATE_LIMIT_ENABLED", "true").lower() != "false",
)

# Login: stops password guessing. Register: stops mass account creation.
LOGIN_LIMIT = "10/minute"
REGISTER_LIMIT = "10/hour"
# Each demo click creates an account, so cap it like registration.
DEMO_LIMIT = "10/hour"
# AI calls cost real quota, so each account gets a small budget.
AI_LIMIT = "10/minute;100/day"


def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """429 in the same {"detail": ...} shape as every other API error."""
    retry_after = int(exc.limit.limit.get_expiry())
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Please wait a moment and try again."},
        headers={"Retry-After": str(retry_after)},
    )
