from datetime import date, datetime, timezone
from typing import Optional
import sqlalchemy as sa
from sqlalchemy import JSON, Boolean, Column, Integer
from sqlmodel import SQLModel, Field, Relationship


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    # Bumped on logout: tokens carry the version they were issued under (see auth_utils)
    token_version: int = Field(default=0, sa_column=Column(Integer, nullable=False, server_default="0"))
    # Throwaway "Try the demo" accounts: pre-filled, deleted after a day, no AI access
    is_demo: bool = Field(default=False, sa_column=Column(Boolean, nullable=False, server_default=sa.false()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    applications: list["Application"] = Relationship(back_populates="user")
    base_cv: Optional["BaseCV"] = Relationship(back_populates="user")


class Application(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    company: str
    role: str
    status: str = Field(default="applied")   # applied / interviewing / offer / rejected
    job_link: Optional[str] = None
    notes: Optional[str] = None
    job_description: Optional[str] = None    # the JD text, stored for tailoring
    date_applied: date = Field(default_factory=date.today)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Last AI fit analysis of job_description (an AnalyzeResponse as JSON). Stored so it
    # is paid for once, not on every view; cleared when the description changes.
    analysis: Optional[dict] = Field(default=None, sa_column=Column(JSON, nullable=True))
    analyzed_at: Optional[datetime] = None

    user_id: Optional[int] = Field(default=None, foreign_key="user.id")
    user: Optional[User] = Relationship(back_populates="applications")


class BaseCV(SQLModel, table=True):
    """The user's master CV, stored as structured JSON fields.

    One per user. The tailor endpoint reads this + a job description
    and uses the LLM to produce a tailored version.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(unique=True, foreign_key="user.id")

    full_name: str
    email: str
    phone: Optional[str] = None
    # JSON columns; the API validates their shape (schemas.BaseCVFields)
    education: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))    # [{school, degree, dates}]
    skills: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))       # ["Python", ...]
    experience: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))   # [{title, company, bullets}]
    projects: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))     # [{name, description, bullets}]

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    user: Optional[User] = Relationship(back_populates="base_cv")
