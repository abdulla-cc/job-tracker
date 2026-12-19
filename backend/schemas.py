import json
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

ShortText = Annotated[str, Field(max_length=300)]
Bullet = Annotated[str, Field(max_length=1000)]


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
    analysis: Optional[AnalyzeResponse] = None
    analyzed_at: Optional[datetime] = None


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    is_demo: bool = False
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---- AI analysis ----

class AnalyzeRequest(BaseModel):
    """What the frontend sends: just the raw job-description text."""
    job_description: str = Field(min_length=20, max_length=50000)


class EducationItem(BaseModel):
    # Blank rows are allowed: the form always shows at least one empty row
    school: ShortText = ""
    degree: ShortText = ""
    dates: ShortText = ""


class ExperienceItem(BaseModel):
    title: ShortText = ""
    company: ShortText = ""
    bullets: list[Bullet] = Field(default_factory=list, max_length=30)


class ProjectItem(BaseModel):
    name: ShortText = ""
    description: Annotated[str, Field(max_length=1000)] = ""
    bullets: list[Bullet] = Field(default_factory=list, max_length=30)


Skills = Annotated[list[ShortText], Field(max_length=100)]


def _parse_legacy_json(value):
    """Older clients sent each list as a JSON string; accept that too."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            raise ValueError("must be a list (or a JSON string holding one)")
    return value


class BaseCVFields(BaseModel):
    education: list[EducationItem] = Field(max_length=20)
    skills: Skills
    experience: list[ExperienceItem] = Field(max_length=20)
    projects: list[ProjectItem] = Field(max_length=20)

    @field_validator("education", "skills", "experience", "projects", mode="before")
    @classmethod
    def accept_legacy_json_strings(cls, value):
        return _parse_legacy_json(value)


class BaseCVCreate(BaseCVFields):
    """What the client sends to save their base CV."""
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=50)


class BaseCVRead(BaseCVFields):
    """What the client gets back: never exposes internal fields."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    phone: Optional[str]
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
