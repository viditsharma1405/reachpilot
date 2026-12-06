"""SMTP mailbox verification (RCPT probe) with catch-all detection.

DISABLED by default (`SMTP_VERIFY_ENABLED=false`). It must run from a host whose outbound
port 25 is open and whose HELO domain has proper DNS (PTR/SPF), otherwise providers block
or blocklist the IP. Measured on 2026-12-06: port 25 was blocked from the development network
(connections to Google and Microsoft MX timed out), which is the normal situation on home and
most cloud networks.

Protocol (no email is ever sent; we stop before DATA):
  EHLO -> MAIL FROM:<probe@our-domain> -> RCPT TO:<random-nonexistent@domain>  (catch-all test)
                                        -> RCPT TO:<candidate@domain>          (mailbox test)
  250 on the random address  => domain is catch-all: every address "exists", result is meaningless
  250 on the candidate        => deliverable
  550/551/553 on the candidate => undeliverable
  4xx (greylisting, rate limits) => unknown, retry later
"""
import secrets
import smtplib
import socket
from dataclasses import dataclass

from app.core.config import get_settings


@dataclass
class VerifyResult:
    address: str
    status: str  # deliverable | undeliverable | catch_all | unknown | unreachable | disabled
    code: int | None = None
    detail: str = ""


def _rcpt(smtp: smtplib.SMTP, address: str) -> tuple[int, str]:
    code, msg = smtp.rcpt(address)
    return code, msg.decode(errors="replace") if isinstance(msg, bytes) else str(msg)


def verify(address: str, mx_hosts: list[str], *, port: int = 25, timeout: float = 10.0,
           smtp_factory=smtplib.SMTP) -> VerifyResult:
    s = get_settings()
    if not s.smtp_verify_enabled:
        return VerifyResult(address, "disabled", detail="SMTP verification is turned off on this server.")
    domain = address.rsplit("@", 1)[-1]
    last_error = "no MX hosts"
    for host in mx_hosts[:2]:
        try:
            smtp = smtp_factory(timeout=timeout)
            smtp.connect(host, port)
        except (OSError, smtplib.SMTPException, socket.timeout) as exc:
            last_error = f"{host}: {type(exc).__name__}"
            continue
        try:
            smtp.ehlo(s.smtp_verify_helo)
            code, _ = smtp.mail(s.smtp_verify_from)
            if code >= 400:
                return VerifyResult(address, "unknown", code, "Server rejected our MAIL FROM.")
            probe = f"rp-{secrets.token_hex(6)}@{domain}"
            c_probe, _ = _rcpt(smtp, probe)
            if 200 <= c_probe < 300:
                return VerifyResult(address, "catch_all", c_probe,
                                    "Domain accepts any address, so the mailbox can't be confirmed.")
            code, msg = _rcpt(smtp, address)
            if 200 <= code < 300:
                return VerifyResult(address, "deliverable", code, "Mailbox accepted at RCPT.")
            if code in (550, 551, 553):
                return VerifyResult(address, "undeliverable", code, msg[:120])
            return VerifyResult(address, "unknown", code, f"Temporary/ambiguous response: {msg[:120]}")
        except (smtplib.SMTPException, OSError) as exc:
            last_error = f"{host}: {type(exc).__name__}"
        finally:
            try:
                smtp.quit()
            except (smtplib.SMTPException, OSError):
                pass
    return VerifyResult(address, "unreachable", None, f"Could not talk to any MX ({last_error}).")
