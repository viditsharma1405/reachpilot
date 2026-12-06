from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models import Founder, MatchResult, Outreach, OutreachEvent, Startup, User
from app.schemas.common import DashboardStats, SystemStatus
from app.services import email_sender, llm, profile_service

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard/stats", response_model=DashboardStats)
def stats(user: User = Depends(current_user), db: Session = Depends(get_db)) -> DashboardStats:
    by_status = dict(
        db.query(Outreach.status, func.count()).filter(Outreach.user_id == user.id).group_by(Outreach.status).all()
    )
    matches = db.query(MatchResult).filter_by(user_id=user.id)
    top = (matches.options(joinedload(MatchResult.founder).joinedload(Founder.startup))
           .order_by(MatchResult.score.desc()).limit(5).all())
    industries = db.query(Startup.industry, func.count()).group_by(Startup.industry).order_by(func.count().desc()).all()
    events = (db.query(OutreachEvent).join(Outreach).options(joinedload(OutreachEvent.outreach).joinedload(Outreach.founder))
              .filter(Outreach.user_id == user.id).order_by(OutreachEvent.created_at.desc()).limit(8).all())
    profile = profile_service.get_or_create(db, user)
    return DashboardStats(
        total_startups=db.query(Startup).count(),
        total_founders=db.query(Founder).count(),
        verified_founders=db.query(Founder).filter(Founder.verification_status == "verified").count(),
        recommended_founders=matches.filter(MatchResult.score >= 50).count(),
        strong_matches=matches.filter(MatchResult.score >= 70).count(),
        emails_generated=sum(by_status.values()),
        drafts=by_status.get("draft", 0),
        approved=by_status.get("approved", 0),
        sent_test=db.query(Outreach).filter(Outreach.user_id == user.id, Outreach.sent_at.isnot(None)).count(),
        replied=by_status.get("replied", 0),
        follow_ups=by_status.get("follow_up", 0),
        rejected=by_status.get("rejected", 0),
        profile_completeness=profile_service.completeness(profile)[0],
        industry_breakdown=[{"industry": i, "count": c} for i, c in industries],
        status_breakdown=[{"status": s, "count": c} for s, c in by_status.items()],
        top_matches=[{"founder_id": m.founder_id, "name": m.founder.full_name, "company": m.founder.startup.name,
                      "designation": m.founder.designation, "score": m.score} for m in top],
        recent_activity=[{"id": e.id, "type": e.event_type, "to_status": e.to_status, "detail": e.detail,
                          "founder": e.outreach.founder.full_name, "outreach_id": e.outreach_id,
                          "at": e.created_at.isoformat()} for e in events],
    )


@router.get("/system/status", response_model=SystemStatus)
def system_status(_: User = Depends(current_user), db: Session = Depends(get_db)) -> SystemStatus:
    s = get_settings()
    try:
        db.execute(text("SELECT 1"))
        db_state = "ok"
    except SQLAlchemyError:
        db_state = "error"
    llm_ok = llm.is_available()
    emb_ok = llm.is_available(s.ollama_embed_model)
    return SystemStatus(
        test_mode=True,
        email_backend=s.email_backend,
        test_recipient_configured=bool(s.test_recipient),
        test_recipient_masked=email_sender.mask(s.test_recipient),
        llm_available=llm_ok,
        llm_model=(llm.active_providers()[0] + ":" + llm._model_for(llm.active_providers()[0])) if llm_ok else "template fallback",
        llm_chain=[f"{p}:{llm._model_for(p)}" for p in llm.active_providers()],
        embeddings=f"{s.ollama_embed_model} (local)" if emb_ok else "TF-IDF fallback",
        database=db_state,
    )
