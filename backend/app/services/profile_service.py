from sqlalchemy.orm import Session

from app.models import CandidateProfile, MatchResult, User
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services.resume_parser import ParsedResume
from app.utils.taxonomy import canonical_skills

LIST_FIELDS = ("education", "experience", "projects")

COMPLETENESS_FIELDS = {
    "name": 10, "skills": 20, "education": 15, "experience": 15, "projects": 10,
    "target_roles": 10, "preferred_industries": 10, "interests": 5, "preferred_locations": 5,
}


def get_or_create(db: Session, user: User) -> CandidateProfile:
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).one_or_none()
    if profile is None:
        profile = CandidateProfile(
            user_id=user.id, name=user.full_name, education=[], experience=[], skills=[], projects=[],
            interests=[], target_roles=[], preferred_industries=[], preferred_locations=[],
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def completeness(profile: CandidateProfile) -> tuple[int, list[str]]:
    score, missing = 0, []
    for f, w in COMPLETENESS_FIELDS.items():
        if getattr(profile, f):
            score += w
        else:
            missing.append(f)
    return score, missing


def to_out(profile: CandidateProfile) -> ProfileOut:
    out = ProfileOut.model_validate(profile)
    out.completeness, out.missing_fields = completeness(profile)
    return out


def _invalidate_matches(db: Session, user_id: int) -> None:
    db.query(MatchResult).filter_by(user_id=user_id).delete()


def update(db: Session, profile: CandidateProfile, data: ProfileUpdate) -> CandidateProfile:
    payload = data.model_dump()
    payload["skills"] = canonical_skills(payload["skills"])
    for key, value in payload.items():
        setattr(profile, key, value)
    _invalidate_matches(db, profile.user_id)  # stale scores must not survive a profile edit
    db.commit()
    db.refresh(profile)
    return profile


def merge_parsed(db: Session, profile: CandidateProfile, parsed: ParsedResume, filename: str) -> CandidateProfile:
    """Fill empty fields from the resume; never overwrite what the user already typed."""
    if not profile.name and parsed.name:
        profile.name = parsed.name
    for attr in ("location", "linkedin_url", "github_url"):
        if not getattr(profile, attr) and getattr(parsed, attr):
            setattr(profile, attr, getattr(parsed, attr))
    for attr in LIST_FIELDS:
        if not getattr(profile, attr):
            setattr(profile, attr, [item.model_dump() for item in getattr(parsed, attr)])
    profile.skills = canonical_skills(list(profile.skills or []) + parsed.skills)
    if not profile.interests:
        profile.interests = parsed.interests
    profile.resume_filename = filename[:255]
    profile.resume_text = parsed.text[:50000]
    profile.extraction_method = parsed.method
    _invalidate_matches(db, profile.user_id)
    db.commit()
    db.refresh(profile)
    return profile
