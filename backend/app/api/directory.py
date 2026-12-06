"""Startup and founder directory (the curated Indian-startup database)."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import current_user
from app.core.database import get_db
from app.models import Founder, MatchResult, Outreach, Startup, User
from app.schemas.common import (
    EmailDiscoveryOut,
    FounderOut,
    MatchComponents,
    MatchOut,
    StartupOut,
    StartupWithFounders,
)
from app.services import email_discovery

router = APIRouter(prefix="/api", tags=["directory"])


@router.get("/startups", response_model=list[StartupWithFounders])
def list_startups(
    q: str | None = Query(None, max_length=100),
    industry: str | None = None,
    location: str | None = None,
    stage: str | None = None,
    _: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Startup).options(joinedload(Startup.founders))
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(or_(func.lower(Startup.name).like(like), func.lower(Startup.description).like(like)))
    if industry:
        query = query.filter(Startup.industry == industry)
    if location:
        query = query.filter(func.lower(Startup.headquarters).like(f"%{location.lower()}%"))
    if stage:
        query = query.filter(Startup.funding_stage == stage)
    return query.order_by(Startup.name).all()


@router.get("/startups/facets")
def facets(_: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    def distinct(col):
        return sorted(v for (v,) in db.query(col).distinct().all() if v)

    cities = sorted({h.split(",")[0].strip() for h in distinct(Startup.headquarters)})
    return {"industries": distinct(Startup.industry), "locations": cities, "stages": distinct(Startup.funding_stage)}


@router.get("/startups/{startup_id}", response_model=StartupWithFounders)
def get_startup(startup_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.query(Startup).options(joinedload(Startup.founders)).filter_by(id=startup_id).one_or_none()
    if s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Startup not found.")
    return s


@router.get("/founders", response_model=list[FounderOut])
def list_founders(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Founder).options(joinedload(Founder.startup)).order_by(Founder.full_name).all()


@router.get("/founders/{founder_id}")
def get_founder(founder_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    f = db.query(Founder).options(joinedload(Founder.startup)).filter_by(id=founder_id).one_or_none()
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Founder not found.")
    m = db.query(MatchResult).filter_by(user_id=user.id, founder_id=f.id).one_or_none()
    o = db.query(Outreach).filter_by(user_id=user.id, founder_id=f.id).one_or_none()
    cofounders = [
        {"id": c.id, "full_name": c.full_name, "designation": c.designation}
        for c in f.startup.founders if c.id != f.id
    ]
    match = None
    if m:
        match = MatchOut(
            founder=FounderOut.model_validate(f), score=m.score, components=MatchComponents(**m.components),
            reasons=m.reasons, commonalities=m.commonalities, matched_skills=m.matched_skills,
            semantic_method=m.semantic_method, computed_at=m.computed_at,
            outreach_id=o.id if o else None, outreach_status=o.status if o else None,
        ).model_dump()
    from app.models import CandidateProfile
    from app.services.matching import WEIGHTS, weights_for
    prof = db.query(CandidateProfile).filter_by(user_id=user.id).one_or_none()
    return {
        "weights": weights_for(prof) if prof else WEIGHTS,
        "founder": FounderOut.model_validate(f).model_dump(),
        "startup": StartupOut.model_validate(f.startup).model_dump(),
        "cofounders": cofounders,
        "match": match,
        "outreach": {"id": o.id, "status": o.status} if o else None,
    }


@router.get("/founders/{founder_id}/email-discovery", response_model=EmailDiscoveryOut)
async def founder_email_discovery(founder_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    f = db.query(Founder).options(joinedload(Founder.startup)).filter_by(id=founder_id).one_or_none()
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Founder not found.")
    return await run_in_threadpool(email_discovery.discover, db, f)
