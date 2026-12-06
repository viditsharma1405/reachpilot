from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.profile import ProfileOut  # noqa: F401  (re-export convenience)


# ---------- auth ----------
COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789", "1234567890", "qwerty123", "qwertyuiop",
    "iloveyou1", "welcome1", "admin123", "letmein1", "abc12345", "11111111", "00000000", "passw0rd", "india123",
}


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=120)

    @field_validator("password")
    @classmethod
    def _strong_enough(cls, v: str) -> str:
        if v.lower() in COMMON_PASSWORDS:
            raise ValueError("This password is too common. Choose another one.")
        if len(set(v)) < 4:
            raise ValueError("Use at least 4 different characters.")
        if not (any(c.isalpha() for c in v) and any(c.isdigit() for c in v)):
            raise ValueError("Use at least one letter and one number.")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- startups / founders ----------
class FounderBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    designation: str
    linkedin_url: str | None
    verification_status: str
    email_status: str


class StartupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    name: str
    website: str
    domain: str
    description: str
    industry: str
    tags: list[str]
    headquarters: str
    founded_year: int | None
    funding_stage: str | None
    technologies: list[str]
    source_urls: list[str]
    why_selected: str
    verification_status: str
    last_verified: date | None
    mx_status: str | None
    mx_records: list[str]
    mx_checked_at: datetime | None
    email_pattern: dict | None = None


class StartupWithFounders(StartupOut):
    founders: list[FounderBrief]


class StartupBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    website: str
    domain: str
    industry: str
    headquarters: str
    funding_stage: str | None
    description: str
    tags: list[str]
    technologies: list[str]


class FounderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    designation: str
    linkedin_url: str | None
    background: str
    education: list[str]
    previous_companies: list[str]
    expertise: list[str]
    hometown: str | None = None
    activities: list[str] = []
    public_email: str | None
    email_status: str
    email_source_url: str | None
    source_urls: list[str]
    verification_status: str
    last_verified: date | None
    startup: StartupBrief


# ---------- matching ----------
class MatchComponents(BaseModel):
    skill: float
    industry: float
    role: float
    experience: float
    commonality_bonus: float
    contact_fit: float = 0.0  # 0-1: how suitable this co-founder is as the first contact (part of `role`)


class MatchOut(BaseModel):
    founder: FounderOut
    score: float
    components: MatchComponents
    reasons: list[str]
    commonalities: list[str]
    matched_skills: list[str]
    semantic_method: str
    computed_at: datetime | None = None
    outreach_id: int | None = None
    outreach_status: str | None = None


class RecommendationsOut(BaseModel):
    total: int
    semantic_method: str
    weights: dict[str, float]
    results: list[MatchOut]
    stale: bool = False          # profile changed after these scores were computed
    computed_at: datetime | None = None


# ---------- email discovery ----------
class EmailCandidate(BaseModel):
    address: str
    pattern: str
    prior_confidence: float  # ranking score: company format evidence, else heuristic prior
    basis: str = "generic prior"


class EmailDiscoveryOut(BaseModel):
    founder_id: int
    domain: str
    public_email: str | None
    email_status: str
    mx_status: str
    mx_records: list[str]
    mail_provider: str | None = None
    pattern_evidence: dict | None = None
    candidates: list[EmailCandidate]
    smtp_verification: str
    note: str


# ---------- emails / outreach ----------
class GenerateEmailIn(BaseModel):
    founder_id: int
    objective: str | None = Field(default=None, max_length=300)
    tone: str = Field(default="warm", pattern="^(warm|direct|formal)$")
    regenerate: bool = False
    confirm_same_company: bool = False


def single_line(v: str) -> str:
    """Email subjects are a single header line: collapse CR/LF/tabs (prevents header injection and crashes)."""
    import re as _re
    return _re.sub(r"[\r\n\t\x00-\x1f]+", " ", v).strip()


class EmailUpdateIn(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("subject")
    @classmethod
    def _one_line(cls, v: str) -> str:
        v = single_line(v)
        if not v:
            raise ValueError("Subject can't be empty")
        return v


class StatusUpdateIn(BaseModel):
    status: str = Field(pattern="^(draft|approved|sent_test|replied|follow_up|rejected)$")
    note: str = Field(default="", max_length=1000)


class OutreachEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_type: str
    from_status: str | None
    to_status: str | None
    detail: str
    created_at: datetime


class OutreachOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    founder_id: int
    startup_id: int
    founder_name: str
    founder_designation: str
    startup_name: str
    startup_industry: str
    subject: str
    body: str
    word_count: int
    personalization: list[str]
    facts_used: list[str]
    generation_method: str
    generation_warnings: list[str]
    status: str
    notes: str
    match_score: float | None
    created_at: datetime
    updated_at: datetime | None
    approved_at: datetime | None
    sent_at: datetime | None
    sent_to: str | None
    send_attempts: int
    error_detail: str | None
    events: list[OutreachEventOut] = Field(default_factory=list)


class SendResultOut(BaseModel):
    ok: bool
    outreach: OutreachOut
    message: str


class DashboardStats(BaseModel):
    total_startups: int
    total_founders: int
    verified_founders: int
    recommended_founders: int
    strong_matches: int
    emails_generated: int
    drafts: int
    approved: int
    sent_test: int
    replied: int
    follow_ups: int
    rejected: int
    profile_completeness: int
    industry_breakdown: list[dict]
    status_breakdown: list[dict]
    top_matches: list[dict]
    recent_activity: list[dict]


class SystemStatus(BaseModel):
    test_mode: bool
    email_backend: str
    test_recipient_configured: bool
    test_recipient_masked: str | None
    llm_available: bool
    llm_model: str
    llm_chain: list[str] = []
    embeddings: str
    database: str
