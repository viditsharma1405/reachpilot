"""TEST-MODE email delivery.

The recipient is NEVER taken from the request or the founder record. It is always
`TEST_RECIPIENT` from the server environment, and we refuse to send if that address
belongs to any startup domain or founder in our database.
"""
import logging
import smtplib
import ssl
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Founder, Outreach, Startup

log = logging.getLogger(__name__)


class SendBlocked(RuntimeError):
    """Sending refused by a safety rule (configuration problem, not an SMTP failure)."""


class SendFailed(RuntimeError):
    """SMTP / transport failure."""


def mask(addr: str | None) -> str | None:
    if not addr or "@" not in addr:
        return None
    user, dom = addr.split("@", 1)
    return f"{user[:2]}{'*' * max(1, len(user) - 2)}@{dom}"


def resolve_test_recipient(db: Session, settings: Settings) -> str:
    raw = (settings.test_recipient or "").strip()
    if not raw:
        raise SendBlocked("TEST_RECIPIENT is not configured on the server, so nothing can be sent.")
    try:
        addr = validate_email(raw, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise SendBlocked(f"TEST_RECIPIENT is not a valid email address: {exc}") from exc
    domain = addr.split("@", 1)[1].lower()
    if db.query(Startup).filter(func.lower(Startup.domain) == domain).first():
        raise SendBlocked("TEST_RECIPIENT is on a startup's domain. Test sends must go to your own inbox.")
    if db.query(Founder).filter(func.lower(Founder.public_email) == addr.lower()).first():
        raise SendBlocked("TEST_RECIPIENT matches a founder's email. Test sends must go to your own inbox.")
    return addr


def build_message(outreach: Outreach, sender: str, recipient: str) -> EmailMessage:
    msg = EmailMessage()
    subject = " ".join(outreach.subject.split())  # defence in depth: never put CR/LF in a header
    msg["Subject"] = f"[ReachPilot TEST] {subject}"
    msg["From"] = formataddr(("ReachPilot (test mode)", sender))
    msg["To"] = recipient
    msg["Message-ID"] = make_msgid(domain="reachpilot.local")
    msg["X-ReachPilot-Test"] = "true"
    banner = (
        f"--- ReachPilot test send ---\n"
        f"Intended founder: {outreach.founder.full_name} ({outreach.startup.name}). "
        f"This copy was delivered only to your configured test inbox; the founder was not contacted.\n"
        f"-----------------------------\n\n"
    )
    msg.set_content(banner + outreach.body)
    return msg


def deliver(msg: EmailMessage, settings: Settings) -> str:
    """Returns a human-readable delivery description. Raises SendFailed."""
    if settings.email_backend == "smtp":
        if not (settings.smtp_username and settings.smtp_password):
            raise SendBlocked("SMTP credentials are not configured (SMTP_USERNAME / SMTP_PASSWORD).")
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                if settings.smtp_use_tls:
                    smtp.starttls(context=ssl.create_default_context())
                smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(msg)
        except smtplib.SMTPAuthenticationError as exc:
            raise SendFailed("SMTP authentication failed — check SMTP_USERNAME / app password.") from exc
        except (smtplib.SMTPException, OSError) as exc:
            raise SendFailed(f"SMTP error: {exc.__class__.__name__}: {exc}") from exc
        return f"Sent via SMTP ({settings.smtp_host})"

    # File backend: write a real RFC-822 .eml to the outbox (local development / demo)
    out = Path(settings.outbox_dir)
    try:
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{datetime.now(UTC):%Y%m%dT%H%M%S}-{abs(hash(msg['Message-ID'])) % 10**8}.eml"
        path.write_bytes(bytes(msg))
    except OSError as exc:
        raise SendFailed(f"Could not write to outbox: {exc}") from exc
    return f"Written to local outbox file {path.name} (EMAIL_BACKEND=file)"
