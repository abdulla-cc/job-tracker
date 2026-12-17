"""Application queries shared by the routes."""
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlmodel import Session, select

from models import Application, User


def get_application_or_404(application_id: int, user: User, session: Session) -> Application:
    """Fetch an application by id that belongs to the user, or raise a 404.

    Returns 404 whether the row doesn't exist *or* belongs to another user,
    so we never confirm a non-owner that the resource exists.
    """
    application = session.get(Application, application_id)
    if application is None or application.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} not found",
        )
    return application


def _escape_like(term: str) -> str:
    """Escape LIKE wildcards so a search for "%" or "_" matches them literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_applications(
    session: Session,
    user: User,
    status_filter: Optional[str],
    q: Optional[str],
    limit: int,
    offset: int,
) -> tuple[list[Application], int]:
    """Return one page of the user's applications, newest first, plus the total match count."""
    filters = [Application.user_id == user.id]
    if status_filter:
        filters.append(Application.status == status_filter)
    term = (q or "").strip()
    if term:
        pattern = f"%{_escape_like(term)}%"
        filters.append(
            or_(
                Application.company.ilike(pattern, escape="\\"),
                Application.role.ilike(pattern, escape="\\"),
            )
        )

    total = session.exec(select(func.count()).select_from(Application).where(*filters)).one()
    page = session.exec(
        select(Application)
        .where(*filters)
        .order_by(Application.date_applied.desc(), Application.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return page, total
