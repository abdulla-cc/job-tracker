from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlmodel import Session

import ai_service

from database import get_session
from dependencies import get_ai_user, get_current_user
from models import Application, User
from rate_limit import AI_LIMIT, key_by_user_or_ip, limiter
from routers.ai import raise_for_ai_error
from services.cv import load_cv_for_ai
from schemas import AnalyzeResponse, ApplicationCreate, ApplicationRead, ApplicationStatus, ApplicationUpdate
from services.applications import get_application_or_404, search_applications

router = APIRouter(prefix="/applications", tags=["applications"])

MIN_JD_LENGTH = 20  # same floor as AnalyzeRequest


@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    data = payload.model_dump()
    if data["date_applied"] is None:
        data["date_applied"] = date.today()

    # user_id comes from the JWT, never from the client
    application = Application(**data, user_id=user.id)
    session.add(application)
    session.commit()
    session.refresh(application)
    return application


@router.get("", response_model=list[ApplicationRead])
def list_applications(
    response: Response,
    status_filter: Optional[ApplicationStatus] = Query(
        None, alias="status", description="Only applications in this column"
    ),
    q: Optional[str] = Query(
        None, max_length=100, description="Case-insensitive search in company and role"
    ),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """List the user's applications, newest first.

    The X-Total-Count header holds the number of matches before paging,
    so clients can tell when there are more results than they fetched.
    """
    page, total = search_applications(session, user, status_filter, q, limit, offset)
    response.headers["X-Total-Count"] = str(total)
    return page


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(
    application_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return get_application_or_404(application_id, user, session)


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(
    application_id: int,
    payload: ApplicationUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = get_application_or_404(application_id, user, session)
    before_jd = application.job_description
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(application, field, value)
    if "job_description" in changes and changes["job_description"] != before_jd:
        # The stored analysis described the old text
        application.analysis = None
        application.analyzed_at = None
    session.add(application)
    session.commit()
    session.refresh(application)
    return application


@router.post("/{application_id}/analysis", response_model=ApplicationRead)
@limiter.limit(AI_LIMIT, key_func=key_by_user_or_ip)
def analyze_application(
    request: Request,
    application_id: int,
    user: User = Depends(get_ai_user),
    session: Session = Depends(get_session),
):
    """Analyze this application's saved job description against the user's CV
    and store the result on the application."""
    application = get_application_or_404(application_id, user, session)
    description = (application.job_description or "").strip()
    if len(description) < MIN_JD_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Add a job description (at least 20 characters) before analyzing.",
        )
    cv = load_cv_for_ai(session, user)
    result = ai_service.analyze(description, cv)
    raise_for_ai_error(result, "analysis")

    application.analysis = AnalyzeResponse.model_validate(result).model_dump()
    application.analyzed_at = datetime.now(timezone.utc)
    session.add(application)
    session.commit()
    session.refresh(application)
    return application


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    application_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = get_application_or_404(application_id, user, session)
    session.delete(application)
    session.commit()
