"""Base CV storage and loading."""
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlmodel import Session, select

from models import BaseCV, User
from schemas import BaseCVCreate


def get_cv(session: Session, user: User) -> Optional[BaseCV]:
    return session.exec(select(BaseCV).where(BaseCV.user_id == user.id)).first()


def save_cv(session: Session, user: User, payload: BaseCVCreate) -> BaseCV:
    """Create or replace the user's CV (one per user)."""
    cv = get_cv(session, user)
    if cv is None:
        cv = BaseCV(**payload.model_dump(), user_id=user.id)
    else:
        for field, value in payload.model_dump().items():
            setattr(cv, field, value)
        cv.updated_at = datetime.now(timezone.utc)
    session.add(cv)
    session.commit()
    session.refresh(cv)
    return cv


def load_cv_for_ai(session: Session, user: User) -> dict:
    """Load the user's saved CV as a dict for the AI prompts.

    400 if they haven't saved one, or if a stored JSON field doesn't parse
    (older rows could hold invalid JSON; better a clear message than a 500).
    """
    cv = get_cv(session, user)
    if cv is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Save your CV on the My CV page first. The AI compares the job against it.",
        )
    try:
        return {
            "full_name": cv.full_name,
            "email": cv.email,
            "phone": cv.phone,
            "education": json.loads(cv.education),
            "skills": json.loads(cv.skills),
            "experience": json.loads(cv.experience),
            "projects": json.loads(cv.projects),
        }
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your saved CV could not be read. Please re-save it on the My CV page.",
        )
