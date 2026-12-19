from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select

import auth_utils
from auth_utils import COOKIE_NAME, JWT_EXPIRE_MINUTES, create_access_token, hash_password, verify_password
from database import get_session
from dependencies import find_user, get_current_user, oauth2_scheme
from models import User
from rate_limit import DEMO_LIMIT, LOGIN_LIMIT, REGISTER_LIMIT, limiter
from schemas import Token, UserCreate, UserRead
from services.demo import create_demo_user

router = APIRouter(prefix="/auth", tags=["auth"])


def start_session(response: Response, user: User) -> Token:
    token = create_access_token(user.id, user.token_version)
    # Browsers get the token as an httpOnly cookie that scripts cannot read, so an
    # XSS bug can't steal it. The body copy is for API clients and Swagger /docs.
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=JWT_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=auth_utils.COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return Token(access_token=token)


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
@limiter.limit(REGISTER_LIMIT)
def register(request: Request, payload: UserCreate, session: Session = Depends(get_session)):
    existing = session.exec(select(User).where(User.email == payload.email)).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.post("/login", response_model=Token)
@limiter.limit(LOGIN_LIMIT)
def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
):
    user = session.exec(select(User).where(User.email == form_data.username)).first()

    # Same error whether the email is unknown or the password is wrong:
    # never reveal which, or you help an attacker enumerate accounts.
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return start_session(response, user)


@router.post("/demo", response_model=Token, status_code=status.HTTP_201_CREATED)
@limiter.limit(DEMO_LIMIT)
def start_demo(request: Request, response: Response, session: Session = Depends(get_session)):
    """Create a throwaway pre-filled account and sign in as it."""
    return start_session(response, create_demo_user(session))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    bearer: Optional[str] = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
):
    """End the session: clear the cookie and revoke every token issued so far.

    Always succeeds, even with an expired or missing session, so the browser
    can always get rid of its cookie. Signs the user out on all their devices.
    """
    user = find_user(request, bearer, session)
    if user is not None:
        user.token_version += 1
        session.add(user)
        session.commit()
    response.delete_cookie(
        COOKIE_NAME, path="/", secure=auth_utils.COOKIE_SECURE, httponly=True, samesite="lax"
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead)
def read_me(current_user: User = Depends(get_current_user)):
    return current_user
