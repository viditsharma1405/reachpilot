import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.core import rate_limit
from app.core.config import get_settings
from app.core.database import get_db
from app.models import User
from app.schemas.profile import ProfileOut, ProfileUpdate, ResumeParseResult
from app.services import profile_service
from app.services.resume_parser import ResumeError, parse_resume

router = APIRouter(prefix="/api/profile", tags=["profile"])
log = logging.getLogger(__name__)


@router.get("", response_model=ProfileOut)
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)) -> ProfileOut:
    return profile_service.to_out(profile_service.get_or_create(db, user))


@router.put("", response_model=ProfileOut)
def update_profile(data: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)) -> ProfileOut:
    profile = profile_service.get_or_create(db, user)
    return profile_service.to_out(profile_service.update(db, profile, data))


@router.post("/resume", response_model=ResumeParseResult)
async def upload_resume(
    file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)
) -> ResumeParseResult:
    rate_limit.check("ai", str(user.id))
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    name = (file.filename or "resume.pdf").replace("/", "_").replace("\\", "_")
    if not name.lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF resumes are supported.")
    data = await file.read(max_bytes + 1)  # never read more than the limit into memory
    try:
        parsed = await run_in_threadpool(parse_resume, data, max_bytes, True)
    except ResumeError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    profile = profile_service.get_or_create(db, user)
    had_data = bool(profile.education or profile.experience or profile.projects or profile.skills)
    previous = profile_service.to_out(profile) if had_data else None
    profile, replaced, kept = profile_service.apply_resume(db, profile, parsed, name)
    log.info("Parsed resume for user %s via %s (%d chars); replaced %s", user.id, parsed.method,
             len(parsed.text), replaced)
    return ResumeParseResult(
        profile=profile_service.to_out(profile), extraction_method=parsed.method,
        warnings=parsed.warnings, characters_extracted=len(parsed.text),
        replaced_sections=replaced, kept_sections=kept, previous_profile=previous,
    )
