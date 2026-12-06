"""Email drafts and outreach tracking."""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session, joinedload

from app.api.deps import current_user
from app.core import rate_limit
from app.core.config import get_settings
from app.core.database import get_db
from app.models import Outreach, User
from app.schemas.common import EmailUpdateIn, GenerateEmailIn, OutreachOut, SendResultOut, StatusUpdateIn
from app.services import outreach_service, profile_service
from app.services.outreach_service import OutreachError

router = APIRouter(prefix="/api", tags=["emails"])


def _raise(exc: OutreachError):
    raise HTTPException(exc.status_code, str(exc)) from exc


@router.post("/emails/generate", response_model=OutreachOut)
async def generate_email(data: GenerateEmailIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit.check("ai", str(user.id))
    profile = profile_service.get_or_create(db, user)
    if not (profile.name and (profile.skills or profile.projects or profile.experience or profile.education)):
        raise HTTPException(400, "Add your name and at least your skills, a project or education before generating emails.")
    try:
        o = await run_in_threadpool(outreach_service.generate, db, user.id, profile, data.founder_id,
                                    data.objective, data.tone, data.regenerate, data.confirm_same_company)
    except OutreachError as exc:
        _raise(exc)
    return outreach_service.to_out(db, o)


@router.get("/emails/{outreach_id}", response_model=OutreachOut)
def get_email(outreach_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        return outreach_service.to_out(db, outreach_service.get_owned(db, user.id, outreach_id))
    except OutreachError as exc:
        _raise(exc)


@router.put("/emails/{outreach_id}", response_model=OutreachOut)
def update_email(outreach_id: int, data: EmailUpdateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        o = outreach_service.get_owned(db, user.id, outreach_id)
        outreach_service.update_content(db, o, data.subject, data.body)
        return outreach_service.to_out(db, outreach_service.get_owned(db, user.id, outreach_id))
    except OutreachError as exc:
        _raise(exc)


@router.post("/emails/{outreach_id}/approve", response_model=OutreachOut)
def approve_email(outreach_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        o = outreach_service.get_owned(db, user.id, outreach_id)
        outreach_service.approve(db, o)
        return outreach_service.to_out(db, outreach_service.get_owned(db, user.id, outreach_id))
    except OutreachError as exc:
        _raise(exc)


@router.post("/emails/{outreach_id}/send-test", response_model=SendResultOut)
async def send_test_email(outreach_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit.check("send_test", str(user.id))
    try:
        o = outreach_service.get_owned(db, user.id, outreach_id)
        ok, message = await run_in_threadpool(outreach_service.send_test, db, o, get_settings())
    except OutreachError as exc:
        _raise(exc)
    return SendResultOut(ok=ok, message=message,
                         outreach=outreach_service.to_out(db, outreach_service.get_owned(db, user.id, outreach_id)))


@router.get("/outreach", response_model=list[OutreachOut])
def list_outreach(
    status: str | None = Query(None, pattern="^(draft|approved|sent_test|replied|follow_up|rejected)$"),
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    q = (db.query(Outreach).options(joinedload(Outreach.founder), joinedload(Outreach.startup), joinedload(Outreach.events))
         .filter(Outreach.user_id == user.id))
    if status:
        q = q.filter(Outreach.status == status)
    return [outreach_service.to_out(db, o) for o in q.order_by(Outreach.updated_at.desc()).all()]


@router.put("/outreach/{outreach_id}/status", response_model=OutreachOut)
def update_status(outreach_id: int, data: StatusUpdateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        o = outreach_service.get_owned(db, user.id, outreach_id)
        outreach_service.set_status(db, o, data.status, data.note)
        return outreach_service.to_out(db, outreach_service.get_owned(db, user.id, outreach_id))
    except OutreachError as exc:
        _raise(exc)


@router.delete("/outreach/{outreach_id}", status_code=204)
def delete_outreach(outreach_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        o = outreach_service.get_owned(db, user.id, outreach_id)
    except OutreachError as exc:
        _raise(exc)
    if o.status in ("sent_test", "replied", "follow_up"):
        raise HTTPException(409, "Sent emails are kept for your records and can't be deleted.")
    db.delete(o)
    db.commit()
