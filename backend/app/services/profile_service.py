from sqlalchemy.orm import Session

from app.models import CandidateProfile, User
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services.resume_parser import ParsedResume
from app.utils.taxonomy import canonical_skills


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


def update(db: Session, profile: CandidateProfile, data: ProfileUpdate) -> CandidateProfile:
    payload = data.model_dump()
    payload["skills"] = canonical_skills(payload["skills"])
    for key, value in payload.items():
        setattr(profile, key, value)
    # Matches are kept; the API reports them as stale until the user re-runs matching.
    db.commit()
    db.refresh(profile)
    return profile


RESUME_SECTIONS = ("education", "experience", "projects")


def apply_resume(db: Session, profile: CandidateProfile, parsed: ParsedResume,
                 filename: str) -> tuple[CandidateProfile, list[str], list[str]]:
    """Apply a newly uploaded resume to the profile.

    The resume is the source of truth for resume-derived sections, so a new upload REPLACES
    name, location, links, education, experience, projects and skills. Preferences the resume
    can't know (target roles, industries, cities, headline, outreach goal) are kept.
    A section is only replaced when the new resume actually yielded data for it, so a weak
    parse never wipes good data. Returns (profile, replaced_sections, kept_sections).
    """
    replaced: list[str] = []
    kept: list[str] = []

    def put(attr: str, value, label: str) -> None:
        if value:
            if getattr(profile, attr) != value:
                setattr(profile, attr, value)
                replaced.append(label)
        elif getattr(profile, attr):
            kept.append(label)  # resume had nothing for it: keep what's there

    put("name", parsed.name, "name")
    put("location", parsed.location, "location")
    put("linkedin_url", parsed.linkedin_url, "LinkedIn URL")
    put("github_url", parsed.github_url, "GitHub URL")
    for attr in RESUME_SECTIONS:
        put(attr, [item.model_dump() for item in getattr(parsed, attr)], attr)
    put("skills", canonical_skills(parsed.skills), "skills")
    if parsed.interests:
        merged = list(dict.fromkeys((profile.interests or []) + parsed.interests))
        if merged != (profile.interests or []):
            profile.interests = merged
            replaced.append("interests (added)")

    profile.resume_filename = filename[:255]
    profile.resume_text = parsed.text[:50000]
    profile.extraction_method = parsed.method
    db.commit()
    db.refresh(profile)
    return profile, replaced, kept
