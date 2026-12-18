import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash

load_dotenv()

# ---- Password hashing (Argon2id) ----
password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password for storage. Never store the plaintext."""
    return password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a login attempt against the stored hash, in constant time."""
    return password_hash.verify(plain_password, hashed_password)


# ---- JWT ----
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "30"))

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is not set. Add it to backend/.env")
if len(JWT_SECRET) < 32:
    # A short secret can be brute-forced offline from any issued token
    raise RuntimeError(
        "JWT_SECRET must be at least 32 characters. Generate one with: "
        'python -c "import secrets; print(secrets.token_hex(32))"'
    )

# ---- Session cookie ----
COOKIE_NAME = "access_token"
# Browsers only send Secure cookies over HTTPS. Set COOKIE_SECURE=false for plain-http local dev.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() != "false"
# Cookie-authenticated requests that change data must carry this header; a form on
# another site cannot add it, which stops cross-site request forgery.
CSRF_HEADER = "x-requested-with"


def create_access_token(user_id: int, token_version: int = 0) -> str:
    """Create a signed JWT identifying the user, expiring after the configured window.

    token_version ("tv") is compared with the user's current value on every
    request, so logging out (which bumps it) revokes tokens already issued.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "tv": token_version,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token_claims(token: str) -> Optional[tuple[int, int]]:
    """Return (user_id, token_version) from a valid token, or None if invalid/expired.

    Tokens issued before versions existed have no "tv" claim and count as version 0.
    """
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return int(payload["sub"]), int(payload.get("tv", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


def decode_access_token(token: str) -> Optional[int]:
    """Return just the user_id from a valid token, or None if invalid/expired."""
    claims = decode_token_claims(token)
    return claims[0] if claims else None
