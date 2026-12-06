from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import current_user
from app.core.database import get_db
from app.models import CandidateProfile, Founder, MatchResult, Outreach, Startup, User
from app.schemas.common import FounderOut, MatchComponents, MatchOut, RecommendationsOut
from app.services import matching, profile_service
from app.utils.taxonomy import ROLE_FAMILIES, role_family

router = APIRouter(prefix="/api/matching", tags=["matching"])


def _serialise(db: Session, user_id: int, rows: list[MatchResult]) -> list[MatchOut]:
    outreach = {o.founder_id: o for o in db.query(Outreach).filter_by(user_id=user_id).all()}
    out = []
    for m in rows:
        o = outreach.get(m.founder_id)
        out.append(MatchOut(
            founder=FounderOut.model_validate(m.founder), score=m.score,
            components=MatchComponents(**m.components), reasons=m.reasons, commonalities=m.commonalities,
            matched_skills=m.matched_skills, semantic_method=m.semantic_method, computed_at=m.computed_at,
            outreach_id=o.id if o else None, outreach_status=o.status if o else None,
        ))
    return out


@router.post("/recommendations", response_model=RecommendationsOut)
async def compute(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = profile_service.get_or_create(db, user)
    try:
        _, method = await run_in_threadpool(matching.compute_recommendations, db, profile)
    except matching.ProfileIncomplete as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return _query(db, user)


@router.get("/recommendations", response_model=RecommendationsOut)
def get_recommendations(
    industry: str | None = None,
    location: str | None = None,
    stage: str | None = None,
    role: str | None = Query(None, description="Only startups relevant to this target role family"),
    min_score: float = Query(0, ge=0, le=100),
    limit: int = Query(100, ge=1, le=500),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return _query(db, user, industry, location, stage, role, min_score, limit)


def _query(db: Session, user: User, industry: str | None = None, location: str | None = None,
           stage: str | None = None, role: str | None = None, min_score: float = 0, limit: int = 100):
    q = (db.query(MatchResult).join(Founder, MatchResult.founder_id == Founder.id)
         .join(Startup, Founder.startup_id == Startup.id)
         .options(joinedload(MatchResult.founder).joinedload(Founder.startup))
         .filter(MatchResult.user_id == user.id, MatchResult.score >= min_score))
    if industry:
        q = q.filter(Startup.industry == industry)
    if location:
        q = q.filter(Startup.headquarters.ilike(f"%{location}%"))
    if stage:
        q = q.filter(Startup.funding_stage == stage)
    rows = matching.order_results(q.all())  # best founder per startup first, then co-founders
    if role:
        fam = role_family(role)
        if fam:
            spec = ROLE_FAMILIES[fam]
            rows = [r for r in rows if not spec["industries"] or r.founder.startup.industry in spec["industries"]
                    or set(spec["skills"]) & set(r.matched_skills)]
    total = len(rows)
    method = rows[0].semantic_method if rows else "none"
    computed_at = db.query(func.max(MatchResult.computed_at)).filter(MatchResult.user_id == user.id).scalar()
    updated_at = db.query(CandidateProfile.updated_at).filter_by(user_id=user.id).scalar()
    stale = bool(computed_at and updated_at and updated_at > computed_at)
    prof = db.query(CandidateProfile).filter_by(user_id=user.id).one_or_none()
    weights = matching.weights_for(prof) if prof else matching.WEIGHTS
    return RecommendationsOut(total=total, semantic_method=method, weights=weights,
                              results=_serialise(db, user.id, rows[:limit]), stale=stale, computed_at=computed_at)
