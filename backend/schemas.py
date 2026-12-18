from datetime import date, datetime
from typing import Annotated, Literal, Optional
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

# The four Kanban columns. Anything else would be stored but never rendered.
ApplicationStatus = Literal["applied", "interviewing", "offer", "rejected"]

# Trimmed, non-blank text ("   " is rejected, "  Acme " becomes "Acme")
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
JobDescription = Annotated[str, Field(max_length=50000)]


class ApplicationCreate(BaseModel):
    company: RequiredText
    role: RequiredText
    status: ApplicationStatus = "applied"
    job_link: Optional[str] = None
    notes: Optional[str] = None
    job_description: Optional[JobDescription] = None
    date_applied: Optional[date] = None   # None -> server fills today


class ApplicationUpdate(BaseModel):
    """Partial update: only fields the client sends are changed."""

    company: Optional[RequiredText] = None
    role: Optional[RequiredText] = None
    status: Optional[ApplicationStatus] = None
    job_link: Optional[str] = None
    notes: Optional[str] = None
    job_description: Optional[JobDescription] = None
    date_applied: Optional[date] = None

    @model_validator(mode="after")
    def reject_null_for_required_fields(self):
        # Omitting a field leaves it unchanged; sending null for a NOT NULL
        # column would otherwise crash at commit time with a 500.
        for field in ("company", "role", "status", "date_applied"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    role: str
    status: str
    job_link: Optional[str]
    notes: Optional[str]
    job_description: Optional[str]
    date_applied: date
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---- AI analysis ----

class AnalyzeRequest(BaseModel):
    """What the frontend sends: just the raw job-description text."""
    job_description: str = Field(min_length=20, max_length=50000)


class AnalyzeResponse(BaseModel):
    """Successful analysis result. Also the schema the model must answer in."""
    requirements: list[str]
    nice_to_haves: list[str]
    fit_score: int = Field(ge=0, le=100)
    fit_reasoning: str
    emphasize: list[str]

    @field_validator("fit_score", mode="before")
    @classmethod
    def round_score(cls, value):
        # Models sometimes answer 72.5; accept it as 72 rather than failing
        return round(value) if isinstance(value, float) else value


# ---- Base CV ----

class BaseCVCreate(BaseModel):
    """What the client sends to save their base CV."""
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: Optional[str] = None
    education: str = Field(min_length=10)     # JSON string
    skills: str = Field(min_length=2)         # JSON string
    experience: str = Field(min_length=10)    # JSON string
    projects: str = Field(min_length=10)      # JSON string


class BaseCVRead(BaseModel):
    """What the client gets back — never exposes internal fields."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    phone: Optional[str]
    education: str
    skills: str
    experience: str
    projects: str
    created_at: datetime
    updated_at: datetime


# ---- CV Tailoring ----

class TailorRequest(BaseModel):
    """What the frontend sends: the job description to tailor for."""
    job_description: str = Field(min_length=20, max_length=50000)


class TailoredExperience(BaseModel):
    title: str
    company: str = ""
    bullets: list[str]


class TailoredProject(BaseModel):
    name: str
    description: str = ""
    bullets: list[str]


class TailorResponse(BaseModel):
    """The tailored CV. Also the schema the model must answer in."""
    summary: str                          # 1-paragraph custom intro
    skills: list[str]                     # reordered: matching skills first
    experience: list[TailoredExperience]  # rewritten bullets
    projects: list[TailoredProject]       # rewritten bullets
