from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from database import get_session
from dependencies import get_current_user
from models import User
from schemas import BaseCVCreate, BaseCVRead
from services.cv import get_cv, save_cv

router = APIRouter(prefix="/cv", tags=["cv"])


@router.post("", response_model=BaseCVRead, status_code=status.HTTP_201_CREATED)
def save_base_cv(
    payload: BaseCVCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Save or update the user's base CV. One CV per user - upsert logic."""
    return save_cv(session, user, payload)


@router.get("", response_model=BaseCVRead)
def get_base_cv(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Retrieve the user's base CV. 404 if they haven't created one yet."""
    cv = get_cv(session, user)
    if cv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No CV found. Create one first with POST /cv.",
        )
    return cv
