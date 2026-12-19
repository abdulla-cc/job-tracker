from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from auth_utils import COOKIE_NAME, CSRF_HEADER, decode_token_claims
from database import get_session
from models import User

# Reads "Authorization: Bearer <token>" (API clients, Swagger /docs). auto_error is off
# because browsers authenticate with the httpOnly session cookie instead.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def find_user(request: Request, bearer: Optional[str], session: Session) -> Optional[User]:
    """Resolve the caller from a bearer token or the session cookie, or None.

    A cookie is sent automatically by the browser, so a data-changing request
    that relies on one must also carry the CSRF header; bearer tokens must be
    added deliberately by the caller and need no extra check.
    """
    token = bearer
    from_cookie = False
    if not token:
        token = request.cookies.get(COOKIE_NAME)
        from_cookie = True
    if not token:
        return None

    if from_cookie and request.method not in SAFE_METHODS and not request.headers.get(CSRF_HEADER):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing CSRF header")

    claims = decode_token_claims(token)
    if claims is None:
        return None
    user_id, version = claims
    user = session.get(User, user_id)
    if user is None or user.token_version != version:
        return None  # unknown user, or the token was revoked by a logout
    return user


def get_current_user(
    request: Request,
    bearer: Optional[str] = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
) -> User:
    """Resolve the logged-in user, or raise 401."""
    user = find_user(request, bearer, session)
    if user is None:
        raise unauthorized()
    return user


def get_ai_user(user: User = Depends(get_current_user)) -> User:
    """Like get_current_user, but refuses demo accounts: anyone can create one
    with a click, so letting them spend AI quota would defeat the per-account limit."""
    if user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="AI features are turned off in the demo. Create a free account to use them.",
        )
    return user
