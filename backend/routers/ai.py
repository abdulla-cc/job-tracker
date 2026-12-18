from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session

import ai_service
from database import get_session
from dependencies import get_current_user
from models import User
from rate_limit import AI_LIMIT, key_by_user_or_ip, limiter
from schemas import AnalyzeRequest, AnalyzeResponse, TailorRequest, TailorResponse
from services.cv import load_cv_for_ai

router = APIRouter(tags=["ai"])


def _raise_for_ai_error(result: dict, action: str) -> None:
    """Map ai_service error results to HTTP errors without leaking details."""
    if "error" not in result:
        return
    if result["error"] == "groq_api_error":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI {action} is temporarily unavailable. Please try again.",
        )
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Could not parse the AI response. Please try again.",
    )


@router.post("/analyze", response_model=AnalyzeResponse)
@limiter.limit(AI_LIMIT, key_func=key_by_user_or_ip)
def analyze_job_description(
    request: Request,
    payload: AnalyzeRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Analyze a job description against the logged-in user's saved CV."""
    cv = load_cv_for_ai(session, user)
    result = ai_service.analyze(payload.job_description, cv)
    _raise_for_ai_error(result, "analysis")
    return result


@router.post("/tailor-cv", response_model=TailorResponse)
@limiter.limit(AI_LIMIT, key_func=key_by_user_or_ip)
def tailor_cv_endpoint(
    request: Request,
    payload: TailorRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Rewrite the user's saved CV for a specific job description."""
    cv = load_cv_for_ai(session, user)
    result = ai_service.tailor_cv(cv, payload.job_description)
    _raise_for_ai_error(result, "tailoring")
    return result
