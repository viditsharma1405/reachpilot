"""Idempotent seed: load data/startups.json into PostgreSQL (upsert by slug / founder name).

Usage (from backend/):  uv run python -m seed.seed [--check-mx]
--check-mx  also runs the live DNS MX lookup for every startup domain.
"""
import json
import sys
from datetime import date
from pathlib import Path

from app.core.database import SessionLocal
from app.models import Founder, Startup

DATA = Path(__file__).resolve().parents[2] / "data" / "startups.json"

STARTUP_FIELDS = ["name", "website", "domain", "description", "industry", "tags", "headquarters", "founded_year",
                  "funding_stage", "technologies", "source_urls", "why_selected", "verification_status", "email_pattern"]
FOUNDER_FIELDS = ["designation", "linkedin_url", "background", "education", "previous_companies", "expertise",
                  "hometown", "activities",
                  "public_email", "email_status", "email_source_url", "source_urls", "verification_status"]


def run(check_mx: bool = False) -> None:
    records = json.loads(DATA.read_text())
    db = SessionLocal()
    created = updated = founders = 0
    try:
        for rec in records:
            s = db.query(Startup).filter_by(slug=rec["slug"]).one_or_none()
            if s is None:
                s = Startup(slug=rec["slug"])
                db.add(s)
                created += 1
            else:
                updated += 1
            for k in STARTUP_FIELDS:
                setattr(s, k, rec.get(k))
            s.last_verified = date.fromisoformat(rec["last_verified"])
            db.flush()
            for fr in rec["founders"]:
                f = db.query(Founder).filter_by(startup_id=s.id, full_name=fr["full_name"]).one_or_none()
                if f is None:
                    f = Founder(startup_id=s.id, full_name=fr["full_name"])
                    db.add(f)
                for k in FOUNDER_FIELDS:
                    setattr(f, k, fr.get(k) if k != "activities" else (fr.get(k) or []))
                f.last_verified = date.fromisoformat(fr["last_verified"])
                founders += 1
        db.commit()
        print(f"Seeded startups: {created} created, {updated} updated; {founders} founders upserted.")

        if check_mx:
            from app.services.email_discovery import refresh_mx
            for s in db.query(Startup).order_by(Startup.name):
                refresh_mx(db, s, force=True)
                print(f"  MX {s.domain:22s} {s.mx_status:12s} {', '.join(s.mx_records[:2])}")
    finally:
        db.close()


if __name__ == "__main__":
    run(check_mx="--check-mx" in sys.argv)
