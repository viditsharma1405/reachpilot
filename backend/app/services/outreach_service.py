"""Outreach lifecycle: generate -> edit -> approve -> send (test) -> track.

Workflow rules
  * One outreach per (user, founder) — enforced by a DB unique constraint and checked here.
  * Editing an approved email moves it back to draft (approval must cover the final text).
  * Only approved emails can be sent; a failed send keeps it approved and records the error.
"""
from datetime import UTC, datetime

from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.models import CandidateProfile, Founder, MatchResult, Outreach, OutreachEvent
from app.schemas.common import OutreachOut
from app.services import email_generator, email_sender
from app.services.email_generator import word_count


class OutreachError(ValueError):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


ALLOWED_MANUAL = {
    "draft": {"approved", "rejected"},
    "approved": {"draft", "rejected"},
    "sent_test": {"replied", "follow_up", "rejected"},
    "follow_up": {"replied", "rejected", "sent_test"},
    "replied": {"follow_up", "rejected"},
    "rejected": {"draft"},
}


def _event(o: Outreach, kind: str, detail: str = "", frm: str | None = None, to: str | None = None) -> None:
    o.events.append(OutreachEvent(event_type=kind, detail=detail[:2000], from_status=frm, to_status=to))


def get_owned(db: Session, user_id: int, outreach_id: int) -> Outreach:
    o = (db.query(Outreach)
         .options(joinedload(Outreach.founder), joinedload(Outreach.startup), joinedload(Outreach.events))
         .filter(Outreach.id == outreach_id, Outreach.user_id == user_id).one_or_none())
    if o is None:
        raise OutreachError("Email not found.", 404)
    return o


def to_out(db: Session, o: Outreach) -> OutreachOut:
    match = db.query(MatchResult.score).filter_by(user_id=o.user_id, founder_id=o.founder_id).scalar()
    return OutreachOut(
        id=o.id, founder_id=o.founder_id, startup_id=o.startup_id,
        founder_name=o.founder.full_name, founder_designation=o.founder.designation,
        startup_name=o.startup.name, startup_industry=o.startup.industry,
        subject=o.subject, body=o.body, word_count=word_count(o.body),
        personalization=o.personalization or [], facts_used=o.facts_used or [],
        generation_method=o.generation_method, generation_warnings=o.generation_warnings or [],
        status=o.status, notes=o.notes or "", match_score=match,
        created_at=o.created_at, updated_at=o.updated_at, approved_at=o.approved_at, sent_at=o.sent_at,
        sent_to=email_sender.mask(o.sent_to), send_attempts=o.send_attempts, error_detail=o.error_detail,
        events=o.events,
    )


def generate(db: Session, user_id: int, profile: CandidateProfile, founder_id: int,
             objective: str | None, tone: str, regenerate: bool, confirm_same_company: bool = False) -> Outreach:
    founder = db.query(Founder).options(joinedload(Founder.startup)).filter_by(id=founder_id).one_or_none()
    if founder is None:
        raise OutreachError("Founder not found.", 404)
    existing = db.query(Outreach).filter_by(user_id=user_id, founder_id=founder_id).one_or_none()
    if existing and not regenerate:
        raise OutreachError(
            f"You already have an email for {founder.full_name} (status: {existing.status}). "
            "Open it to edit, or regenerate it.", 409)
    if existing and existing.status in ("sent_test", "replied", "follow_up"):
        raise OutreachError("This email was already sent. Regenerating it would rewrite history.", 409)
    if not existing and not confirm_same_company:
        # Founders of the same startup compare notes: emailing all of them reads as spam.
        siblings = (db.query(Outreach).join(Founder, Outreach.founder_id == Founder.id)
                    .filter(Outreach.user_id == user_id, Outreach.startup_id == founder.startup_id,
                            Outreach.status != "rejected").all())
        if siblings:
            names = ", ".join(o.founder.full_name for o in siblings)
            raise OutreachError(
                f"You already have an email to {names} at {founder.startup.name}. Writing to several co-founders "
                "of the same startup usually looks like mass outreach. Continue anyway?", 428)

    match = db.query(MatchResult).filter_by(user_id=user_id, founder_id=founder_id).one_or_none()
    g = email_generator.generate(profile, founder, match, objective, tone)
    if existing:
        prev = existing.status
        o = existing
        o.subject, o.body = g.subject, g.body
        o.status, o.approved_at = "draft", None
        _event(o, "regenerated", f"Regenerated with {g.method}", prev, "draft")
    else:
        o = Outreach(user_id=user_id, founder_id=founder.id, startup_id=founder.startup_id,
                     subject=g.subject, body=g.body, status="draft")
        db.add(o)
        _event(o, "generated", f"Draft generated with {g.method}", None, "draft")
    o.personalization, o.facts_used = g.personalization, g.facts_used
    o.generation_method, o.generation_warnings = g.method, g.warnings
    o.error_detail = None
    db.commit()
    return get_owned(db, user_id, o.id)


def update_content(db: Session, o: Outreach, subject: str, body: str) -> Outreach:
    if o.status in ("sent_test", "replied", "follow_up"):
        raise OutreachError("Sent emails can't be edited.", 409)
    changed = subject.strip() != o.subject or body.strip() != o.body
    if not changed:
        return o
    o.subject, o.body = subject.strip(), body.strip()
    prev = o.status
    if prev == "approved":
        o.status, o.approved_at = "draft", None
        _event(o, "edited", "Edited after approval — needs re-approval", prev, "draft")
    else:
        _event(o, "edited", "Draft saved")
    db.commit()
    return o


def approve(db: Session, o: Outreach) -> Outreach:
    if o.status not in ("draft", "approved"):
        raise OutreachError(f"Only drafts can be approved (current status: {o.status}).", 409)
    if word_count(o.body) < 20:
        raise OutreachError("The email body is too short to approve.")
    if o.status == "draft":
        o.status, o.approved_at = "approved", datetime.now(UTC)
        _event(o, "approved", "Approved by user", "draft", "approved")
        db.commit()
    return o


def send_test(db: Session, o: Outreach, settings: Settings) -> tuple[bool, str]:
    if o.status not in ("approved", "follow_up"):
        raise OutreachError("Approve the email before sending a test.", 409)
    try:
        recipient = email_sender.resolve_test_recipient(db, settings)
    except email_sender.SendBlocked as exc:
        raise OutreachError(str(exc), 412) from exc
    sender = settings.smtp_from or settings.smtp_username or "reachpilot@localhost"
    msg = email_sender.build_message(o, sender, recipient)
    o.send_attempts += 1
    try:
        detail = email_sender.deliver(msg, settings)
    except email_sender.SendBlocked as exc:
        db.rollback()
        raise OutreachError(str(exc), 412) from exc
    except email_sender.SendFailed as exc:
        o.error_detail = str(exc)
        _event(o, "send_failed", str(exc))
        db.commit()
        return False, str(exc)
    prev = o.status
    o.status, o.sent_at, o.sent_to, o.error_detail = "sent_test", datetime.now(UTC), recipient, None
    _event(o, "sent_test", f"{detail} → {email_sender.mask(recipient)}", prev, "sent_test")
    db.commit()
    return True, detail


def set_status(db: Session, o: Outreach, status: str, note: str) -> Outreach:
    if status == o.status:
        if note:
            o.notes = note
            _event(o, "note", note)
            db.commit()
        return o
    if status == "sent_test":
        raise OutreachError("Use the send action to mark an email as sent.", 409)
    if status not in ALLOWED_MANUAL.get(o.status, set()):
        raise OutreachError(f"Can't move from '{o.status}' to '{status}'.", 409)
    if status == "approved":
        return approve(db, o)
    prev = o.status
    o.status = status
    if status == "draft":
        o.approved_at = None
    if note:
        o.notes = note
    _event(o, "status_changed", note, prev, status)
    db.commit()
    return o
