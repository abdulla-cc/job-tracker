"""Throwaway demo accounts for the "Try the demo" button.

Each click creates a fresh, pre-filled account, so visitors never see or
change each other's data. Old demo accounts are deleted on the next click.
"""
import secrets
from datetime import date, datetime, timedelta, timezone

from sqlmodel import Session, select

from auth_utils import hash_password
from models import Application, BaseCV, User

DEMO_DOMAIN = "demo.jobtracker.dev"
DEMO_LIFETIME = timedelta(hours=24)

_ANALYSIS = {
    "requirements": ["3+ years of Python", "REST API design", "SQL databases"],
    "nice_to_haves": ["Docker", "CI/CD"],
    "fit_score": 82,
    "fit_reasoning": "Strong match on Python and API work; no production Kubernetes experience.",
    "emphasize": ["FastAPI project", "PostgreSQL migrations"],
}

_CV = {
    "full_name": "Alex Demo",
    "email": f"alex@{DEMO_DOMAIN}",
    "phone": None,
    "education": [{"school": "Example University", "degree": "BSc Computer Science", "dates": "2019-2023"}],
    "skills": ["Python", "FastAPI", "PostgreSQL", "React", "Docker"],
    "experience": [{"title": "Junior Backend Developer", "company": "Sample Co", "bullets": [
        "Built REST endpoints serving 20k requests per day",
        "Cut a slow report query from 12s to 1s with an index",
    ]}],
    "projects": [{"name": "Job Tracker", "description": "Kanban board for job applications", "bullets": [
        "Added Alembic migrations and cookie-based sessions",
    ]}],
}

# (company, role, status, days ago applied, has stored analysis)
_APPLICATIONS = [
    ("Northwind Labs", "Backend Engineer", "applied", 2, True),
    ("Contoso Data", "Python Developer", "applied", 5, False),
    ("Fabrikam", "Full-Stack Engineer", "interviewing", 9, True),
    ("Tailspin Systems", "Platform Engineer", "interviewing", 12, False),
    ("Adventure Works", "Software Engineer", "offer", 20, True),
    ("Litware", "Junior Developer", "rejected", 30, False),
]

_JD = "We are hiring an engineer to build and run Python services. You will design REST APIs, work with SQL databases and ship with CI/CD."


def purge_expired_demos(session: Session) -> int:
    """Delete demo accounts older than DEMO_LIFETIME with their data."""
    cutoff = datetime.now(timezone.utc) - DEMO_LIFETIME
    old = session.exec(select(User).where(User.is_demo == True, User.created_at < cutoff)).all()  # noqa: E712
    for user in old:
        for app in session.exec(select(Application).where(Application.user_id == user.id)).all():
            session.delete(app)
        for cv in session.exec(select(BaseCV).where(BaseCV.user_id == user.id)).all():
            session.delete(cv)
        session.delete(user)
    session.commit()
    return len(old)


def create_demo_user(session: Session) -> User:
    purge_expired_demos(session)
    user = User(
        email=f"demo-{secrets.token_hex(6)}@{DEMO_DOMAIN}",
        hashed_password=hash_password(secrets.token_urlsafe(32)),  # nobody knows it: cookie-only access
        is_demo=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(BaseCV(user_id=user.id, **_CV))
    now = datetime.now(timezone.utc)
    for company, role, status, days_ago, analyzed in _APPLICATIONS:
        session.add(Application(
            company=company, role=role, status=status, user_id=user.id,
            date_applied=date.today() - timedelta(days=days_ago),
            job_description=_JD,
            analysis=_ANALYSIS if analyzed else None,
            analyzed_at=now if analyzed else None,
        ))
    session.commit()
    return user
