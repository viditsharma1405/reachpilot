"""Evaluate email-generation quality per LLM provider across several candidate profiles.

Usage (from backend/, keys in .env):  uv run python -m scripts.eval_email_quality [gemini] [groq]
For each profile it ranks founders, takes the top 10, and asks ONE provider (no fallback) for a draft.
Reports: fact-check pass rate, failure reasons, median latency, word counts. Writes
scripts/eval_results.json. No email is sent; nothing is stored in the outreach table.
"""
import json
import statistics
import sys
import time
from pathlib import Path

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import CandidateProfile, MatchResult, User
from app.services import email_generator as eg
from app.services import llm, matching

PROFILES = {
    "ai_engineer": {
        "name": "Aarav Sharma", "headline": "CS student building AI agents",
        "education": [{"institution": "Indian Institute of Technology Madras", "degree": "B.Tech", "field": "Computer Science", "start_year": "2022", "end_year": "2026"}],
        "experience": [{"company": "Acme Analytics", "title": "Software Engineering Intern", "start": "May 2025", "end": "Jul 2025",
                        "description": "Built REST APIs in Python and FastAPI backed by PostgreSQL."}],
        "projects": [{"name": "AgentDesk", "description": "Built a multi-agent system with LangGraph and RAG over PDFs.", "technologies": ["Python", "LangChain", "RAG", "AI Agents"]}],
        "skills": ["Python", "FastAPI", "PostgreSQL", "React", "LLMs", "AI Agents", "Docker"],
        "interests": ["AI agents", "developer tools"], "target_roles": ["AI/ML Engineer", "Backend Engineer"],
        "preferred_industries": ["AI / ML", "Developer Tools"], "preferred_locations": ["Bengaluru"],
    },
    "product_manager": {
        "name": "Priya Nair", "headline": "Product intern turned aspiring PM",
        "education": [{"institution": "Delhi University", "degree": "BA", "field": "Economics", "start_year": "2021", "end_year": "2024"}],
        "experience": [{"company": "Nykaa", "title": "Product Intern", "start": "Jan 2025", "end": "Jun 2025",
                        "description": "Ran A/B tests on checkout and wrote PRDs for the payments flow."}],
        "projects": [{"name": "SpendLens", "description": "Built a personal-finance dashboard in SQL and Tableau.", "technologies": ["SQL", "Data Analysis"]}],
        "skills": ["Product Management", "SQL", "Data Analysis"],
        "interests": ["fintech", "payments"], "target_roles": ["Product Manager"],
        "preferred_industries": ["Fintech"], "preferred_locations": ["Mumbai", "Bengaluru"],
    },
    "data_engineer": {
        "name": "Rohan Iyer", "headline": "Data engineer, streaming systems",
        "education": [{"institution": "National Institute of Technology Trichy", "degree": "B.E.", "field": "ECE", "start_year": "2019", "end_year": "2023"}],
        "experience": [{"company": "Zeta Labs", "title": "Data Engineer", "start": "Jul 2023", "end": "Present",
                        "description": "Built Kafka and Spark pipelines feeding a ClickHouse warehouse."}],
        "projects": [{"name": "StreamGuard", "description": "Real-time anomaly detection on payment events using Kafka and Python.", "technologies": ["Kafka", "Python"]}],
        "skills": ["Python", "Kafka", "Data Engineering", "ClickHouse", "SQL", "Go"],
        "interests": ["fintech", "data infrastructure"], "target_roles": ["Data Engineer", "Backend Engineer"],
        "preferred_industries": ["Fintech", "Developer Tools"], "preferred_locations": ["Bengaluru"],
    },
}
PACE = {"groq": 25.0, "gemini": 6.0}  # seconds between calls: stay inside free-tier rate limits


def ensure_profile(db, key: str, data: dict) -> CandidateProfile:
    email = f"eval-{key}@example.org"
    user = db.query(User).filter_by(email=email).one_or_none()
    if user is None:
        user = User(email=email, password_hash="!", full_name=data["name"])
        db.add(user)
        db.flush()
    prof = db.query(CandidateProfile).filter_by(user_id=user.id).one_or_none() or CandidateProfile(user_id=user.id)
    for k, v in data.items():
        setattr(prof, k, v)
    db.add(prof)
    db.commit()
    return prof


def main(providers: list[str]) -> None:
    s = get_settings()
    db = SessionLocal()
    results: dict = {}
    for prov in providers:
        s.llm_providers = prov
        rows = []
        for key, data in PROFILES.items():
            prof = ensure_profile(db, key, data)
            matching.compute_recommendations(db, prof)
            top = (db.query(MatchResult).filter_by(user_id=prof.user_id)
                   .order_by(MatchResult.score.desc()).limit(10).all())
            db.commit()  # don't hold a read transaction open across slow/paced LLM calls
            for i, m in enumerate(top):
                if i and PACE.get(prov):
                    time.sleep(PACE[prov])
                llm._cooldown_until.clear()
                fs = eg.build_fact_sheet(prof, m.founder, m, None)
                t = time.time()
                try:
                    draft, notes = eg._llm_draft(fs, "warm")
                    ok, reason, words = True, ("repaired" if notes else ""), eg.word_count(draft.body)
                except llm.LLMUnavailable as e:
                    ok, reason, words = False, str(e)[:160], None
                rows.append({"profile": key, "founder": m.founder.full_name, "ok": ok, "reason": reason,
                             "seconds": round(time.time() - t, 1), "words": words})
                print(f"{prov:7s} {key:16s} {'PASS' if ok else 'FAIL'} {rows[-1]['seconds']:5.1f}s {m.founder.full_name:22s} {reason}", flush=True)
        for r in rows:
            r["rate_limited"] = (not r["ok"]) and ("cooling down" in r["reason"] or "providers failed" in r["reason"])
        attempted = [r for r in rows if not r["rate_limited"]]
        passed = sum(r["ok"] for r in attempted)
        results[prov] = {
            "model": llm._model_for(prov), "passed": passed, "attempted": len(attempted), "total": len(rows),
            "rate_limited": len(rows) - len(attempted), "repaired": sum(r["reason"] == "repaired" for r in rows),
            "median_seconds": statistics.median(r["seconds"] for r in rows),
            "median_words": statistics.median(r["words"] for r in rows if r["words"]) if passed else None,
            "per_profile": {k: f"{sum(r['ok'] for r in rows if r['profile'] == k)}/{sum(r['profile'] == k for r in rows)}" for k in PROFILES},
            "failure_reasons": sorted({r["reason"].split("validation:")[-1].strip()[:90] for r in attempted if not r["ok"]}),
        }
        print(f"RESULT {prov}: {passed}/{len(attempted)} passed (rate-limited {len(rows) - len(attempted)}, "
              f"repaired {results[prov]['repaired']})  {results[prov]['per_profile']}", flush=True)
    out = Path(__file__).with_name("eval_results.json")
    out.write_text(json.dumps({"date": time.strftime("%Y-%m-%d"), "results": results}, indent=2))
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1:] or ["gemini"])
