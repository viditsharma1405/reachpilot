import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_MAX_LIST = 60


def _clean_str_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for v in values or []:
        v = (v or "").strip()
        if v and v.lower() not in seen:
            seen.add(v.lower())
            out.append(v[:80])
    return out[:_MAX_LIST]


class Education(BaseModel):
    institution: str = Field(max_length=200)
    degree: str = Field(default="", max_length=200)
    field: str = Field(default="", max_length=200)
    start_year: str = Field(default="", max_length=10)
    end_year: str = Field(default="", max_length=10)


class Experience(BaseModel):
    company: str = Field(max_length=200)
    title: str = Field(default="", max_length=200)
    start: str = Field(default="", max_length=20)
    end: str = Field(default="", max_length=20)
    description: str = Field(default="", max_length=1500)


class Project(BaseModel):
    name: str = Field(max_length=200)
    description: str = Field(default="", max_length=1500)
    technologies: list[str] = Field(default_factory=list)

    _clean = field_validator("technologies")(_clean_str_list)


class ProfileBase(BaseModel):
    name: str = Field(default="", max_length=120)
    headline: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=120)
    linkedin_url: str = Field(default="", max_length=300)
    github_url: str = Field(default="", max_length=300)
    outreach_goal: str = Field(default="", max_length=300)
    hometown: str = Field(default="", max_length=120)
    activities: list[str] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list, max_length=20)
    experience: list[Experience] = Field(default_factory=list, max_length=30)
    skills: list[str] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list, max_length=30)
    interests: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)

    _clean_lists = field_validator(
        "skills", "interests", "target_roles", "preferred_industries", "preferred_locations", "activities"
    )(_clean_str_list)


class ProfileUpdate(ProfileBase):
    # Validated on input only, so legacy stored values can still be read and fixed.
    @field_validator("linkedin_url", "github_url")
    @classmethod
    def _http_url(cls, v: str) -> str:
        """Only plain http(s) links: blocks javascript:/data: URLs. Bare domains get https:// added."""
        v = (v or "").strip()
        if not v:
            return ""
        if re.match(r"^[a-z][a-z0-9+.-]*:", v, re.I) and not re.match(r"^https?://", v, re.I):
            raise ValueError("must be an http(s) link")
        if not re.match(r"^https?://", v, re.I):
            v = "https://" + v
        if not re.match(r"^https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s<>\"']*)?$", v):
            raise ValueError("must be a valid web address")
        return v


class ProfileOut(ProfileBase):
    model_config = ConfigDict(from_attributes=True)

    resume_filename: str | None = None
    extraction_method: str | None = None
    updated_at: datetime | None = None
    completeness: int = 0
    missing_fields: list[str] = Field(default_factory=list)


class ResumeParseResult(BaseModel):
    profile: ProfileOut
    extraction_method: str
    warnings: list[str] = Field(default_factory=list)
    characters_extracted: int
    replaced_sections: list[str] = Field(default_factory=list)
    kept_sections: list[str] = Field(default_factory=list)
    previous_profile: ProfileOut | None = None  # snapshot for "Undo"
