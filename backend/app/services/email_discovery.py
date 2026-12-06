"""Founder email discovery — the implemented, free part of the pipeline.

Implemented here:
  * Domain from the company's own website (already in the DB).
  * Live DNS MX lookup to confirm the domain accepts mail at all, and which provider.
  * Candidate addresses generated from 8 common corporate patterns, ranked by a heuristic
    prior (our own rough estimate: small startups most often give founders first@domain).
    The priors are a ranking aid, not a measured probability.

Deliberately NOT done automatically (see methodology doc):
  * SMTP RCPT probing — most residential/cloud IPs have port 25 blocked, Google
    Workspace and Microsoft 365 frequently accept-all ("catch-all"), and probing at
    volume harms sender reputation. A candidate is therefore never shown as "verified".
"""
import re
import unicodedata
from datetime import UTC, datetime

import dns.exception
import dns.resolver
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Founder, Startup

PATTERNS = [
    ("{first}@{domain}", 0.42),
    ("{first}.{last}@{domain}", 0.18),
    ("{f}{last}@{domain}", 0.12),
    ("{first}{last}@{domain}", 0.08),
    ("{first}{l}@{domain}", 0.06),
    ("{f}.{last}@{domain}", 0.05),
    ("{last}@{domain}", 0.03),
    ("{first}_{last}@{domain}", 0.02),
]

PROVIDERS = {
    "google.com": "Google Workspace", "googlemail.com": "Google Workspace",
    "outlook.com": "Microsoft 365", "protection.outlook.com": "Microsoft 365",
    "zoho.com": "Zoho Mail", "zoho.in": "Zoho Mail", "pphosted.com": "Proofpoint",
    "mimecast.com": "Mimecast", "amazonaws.com": "Amazon SES/WorkMail",
}


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def name_parts(full_name: str) -> tuple[str, str]:
    parts = [re.sub(r"[^a-z]", "", _ascii(p)) for p in full_name.split()]
    parts = [p for p in parts if p]
    if not parts:
        return "", ""
    return parts[0], (parts[-1] if len(parts) > 1 else "")


def candidates(full_name: str, domain: str) -> list[dict]:
    first, last = name_parts(full_name)
    out, seen = [], set()
    for pat, prior in PATTERNS:
        if ("{last}" in pat or "{l}" in pat) and not last:
            continue
        addr = pat.format(first=first, last=last, f=first[:1], l=last[:1], domain=domain)
        if addr not in seen:
            seen.add(addr)
            out.append({"address": addr, "pattern": pat.replace("@{domain}", ""), "prior_confidence": prior})
    return out


def lookup_mx(domain: str) -> tuple[str, list[str]]:
    """Live MX lookup. Tries the system resolver, then public resolvers (large answers can time out)."""
    public = dns.resolver.Resolver(configure=False)
    public.nameservers = ["1.1.1.1", "8.8.8.8"]
    for resolver in (dns.resolver.get_default_resolver(), public):
        try:
            answers = resolver.resolve(domain, "MX", lifetime=8.0)
            hosts = sorted((r.preference, str(r.exchange).rstrip(".").lower()) for r in answers)
            # Ignore Google's domain-verification pseudo-MX records
            return "valid", [h for _, h in hosts if "mx-verification" not in h]
        except dns.resolver.NXDOMAIN:
            return "no_domain", []
        except dns.resolver.NoAnswer:
            return "no_mx", []
        except (dns.exception.Timeout, dns.resolver.NoNameservers, dns.exception.DNSException):
            continue
    return "lookup_failed", []


def provider_for(mx_hosts: list[str]) -> str | None:
    for h in mx_hosts:
        for key, name in PROVIDERS.items():
            if h.endswith(key):
                return name
    return None


def refresh_mx(db: Session, startup: Startup, force: bool = False) -> Startup:
    fresh = startup.mx_checked_at and (datetime.now(UTC) - startup.mx_checked_at).days < 7
    if fresh and not force:
        return startup
    status, hosts = lookup_mx(startup.domain)
    if status != "lookup_failed" or not startup.mx_status:
        startup.mx_status, startup.mx_records = status, hosts[:5]
        startup.mx_checked_at = datetime.now(UTC)
        db.commit()
    return startup


AGREEMENT_WEIGHT = {"consensus": 1.0, "single source": 0.7, "conflicting": 0.5}


def rank_candidates(full_name: str, domain: str, evidence: dict | None) -> list[dict]:
    """Pattern candidates, re-ranked by the company's published email format when we have evidence."""
    cands = candidates(full_name, domain)
    if not evidence or not evidence.get("pattern"):
        for c in cands:
            c["basis"] = "generic prior"
        return cands
    weight = AGREEMENT_WEIGHT.get(evidence.get("agreement", ""), 0.5)
    share = evidence.get("share") or 0.6
    top = round(min(0.95, share * weight + 0.1), 2)
    for c in cands:
        if c["pattern"] == evidence["pattern"]:
            c["prior_confidence"], c["basis"] = top, f"company format ({evidence.get('agreement')})"
        else:
            c["prior_confidence"] = round(c["prior_confidence"] * (1 - top), 3)
            c["basis"] = "generic prior"
    return sorted(cands, key=lambda c: -c["prior_confidence"])


def discover(db: Session, founder: Founder) -> dict:
    from app.services import email_verifier

    s = refresh_mx(db, founder.startup)
    provider = provider_for(s.mx_records or [])
    evidence = s.email_pattern
    if founder.public_email:
        note = "This address is publicly listed by the founder/company (see source)."
    elif s.mx_status != "valid":
        note = "No working MX record found for this domain, so pattern guesses would likely bounce."
    elif evidence:
        note = (f"Public format data suggests {s.name} uses {evidence['pattern']}@{s.domain} "
                f"({evidence.get('detail', '')}). The top guess uses that format. Founders sometimes use a "
                "different format from employees, so this is still unverified.")
    else:
        note = (f"Domain accepts email{f' (hosted on {provider})' if provider else ''}. No public format data "
                "for this company, so guesses are ranked by a generic prior. None is verified.")
    cands = rank_candidates(founder.full_name, s.domain, evidence) if s.mx_status == "valid" else []
    smtp_state = "disabled" if not get_settings().smtp_verify_enabled else "available"
    if cands and smtp_state == "available":
        r = email_verifier.verify(cands[0]["address"], s.mx_records or [])
        smtp_state = r.status
        note += f" SMTP check on the top guess: {r.status} ({r.detail})"
    return {
        "founder_id": founder.id,
        "domain": s.domain,
        "public_email": founder.public_email,
        "email_status": founder.email_status,
        "mx_status": s.mx_status or "unknown",
        "mx_records": s.mx_records or [],
        "mail_provider": provider,
        "pattern_evidence": evidence,
        "candidates": cands,
        "smtp_verification": smtp_state,
        "note": note,
    }
