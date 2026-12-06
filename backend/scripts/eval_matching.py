"""Offline benchmark for the matching engine.

Six candidate personas, each with *rule-based* relevance labels per startup (0 = not relevant,
1 = plausible, 2 = clearly relevant) derived from the startup's industry/focus, written
independently of the scoring code. It's a sanity benchmark for catching regressions and
comparing algorithm versions, not ground truth: real labels should come from user
feedback (shortlists, sends, replies).

Metrics (per persona, then averaged):
  NDCG@10       ranking quality over the top 10 *distinct startups* in result order
  P@10          share of the top-10 founders whose startup is clearly relevant (label 2)
  MRR           1 / rank of the first clearly relevant founder
  Diversity@10  distinct startups among the top-10 founders (10 = all different)
  ContactFit@10 share of top-10 founders whose designation suits the persona
                (technical co-founder/CTO for engineers; CEO/CPO/COO for business roles)

Usage (from backend/):  uv run python -m scripts.eval_matching [--json out.json]
"""
import json
import math
import re
import sys

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import CandidateProfile, Founder, MatchResult, Startup, User
from app.services import matching

TECH_TITLES = re.compile(r"\b(cto|technology|technical|engineering|architect|chief scientist)\b", re.I)
BIZ_TITLES = re.compile(r"\b(ceo|cpo|coo|product|operating|cmo|marketing|growth)\b", re.I)


def tags_of(s: Startup) -> str:
    return " ".join([s.industry, *(s.tags or []), s.description]).lower()


PERSONAS = {
    "ai_engineer": {
        "profile": {"name": "Asha AI", "skills": ["Python", "PyTorch", "LLMs", "RAG", "AI Agents", "FastAPI", "Docker"],
                    "projects": [{"name": "DocAgent", "description": "Built an LLM agent with RAG over company documents.", "technologies": ["Python", "LLMs", "RAG"]}],
                    "target_roles": ["AI/ML Engineer"], "preferred_industries": ["AI / ML"], "interests": ["LLMs"],
                    "preferred_locations": ["Bengaluru"]},
        "label": lambda s: 2 if s.industry == "AI / ML" else (1 if s.industry in ("Developer Tools", "Data & Analytics") or " ai" in tags_of(s) else 0),
        "tech": True,
    },
    "backend_fintech": {
        "profile": {"name": "Rahul Backend", "skills": ["Java", "Go", "PostgreSQL", "Kafka", "Distributed Systems", "Payments"],
                    "experience": [{"company": "Paytm", "title": "Backend Engineer", "description": "Built payment reconciliation services in Java and Kafka."}],
                    "target_roles": ["Backend Engineer"], "preferred_industries": ["Fintech"], "interests": ["payments"],
                    "preferred_locations": ["Bengaluru", "Mumbai"]},
        "label": lambda s: 2 if s.industry == "Fintech" else (1 if s.industry in ("SaaS", "Developer Tools") else 0),
        "tech": True,
    },
    "pm_consumer": {
        "profile": {"name": "Neha PM", "skills": ["Product Management", "Data Analysis", "SQL", "UI/UX Design"],
                    "experience": [{"company": "Nykaa", "title": "Associate Product Manager", "description": "Owned checkout conversion experiments and user research."}],
                    "target_roles": ["Product Manager"], "preferred_industries": ["Consumer Tech"], "interests": ["consumer apps", "e-commerce"],
                    "preferred_locations": ["Mumbai", "Delhi NCR"]},
        "label": lambda s: 2 if s.industry == "Consumer Tech" else (1 if "consumer" in tags_of(s) or s.industry in ("EdTech", "HealthTech") else 0),
        "tech": False,
    },
    "data_engineer": {
        "profile": {"name": "Vikram Data", "skills": ["Python", "SQL", "Spark", "Kafka", "Data Engineering", "ClickHouse", "dbt"],
                    "projects": [{"name": "StreamLake", "description": "Built a streaming pipeline from Kafka into ClickHouse.", "technologies": ["Kafka", "ClickHouse", "Python"]}],
                    "target_roles": ["Data Engineer"], "preferred_industries": ["Data & Analytics"], "interests": ["data infrastructure"],
                    "preferred_locations": ["Bengaluru", "Pune"]},
        "label": lambda s: 2 if s.industry == "Data & Analytics" or "data engineering" in tags_of(s) or "data pipelines" in tags_of(s)
        else (1 if s.industry in ("Developer Tools", "AI / ML", "SaaS") or "analytics" in tags_of(s) else 0),
        "tech": True,
    },
    "hardware_engineer": {
        "profile": {"name": "Arjun Embedded", "skills": ["C++", "C", "Embedded Systems", "Robotics", "Python"],
                    "projects": [{"name": "CubeSat ADCS", "description": "Built attitude-control firmware for a student satellite.", "technologies": ["C++", "Embedded Systems"]}],
                    "target_roles": ["Software Engineer"], "preferred_industries": ["Deep Tech", "Climate & Energy"], "interests": ["space", "EV"],
                    "activities": ["Student satellite team"], "preferred_locations": ["Bengaluru", "Chennai", "Hyderabad"]},
        "label": lambda s: 2 if s.industry in ("Deep Tech", "Climate & Energy") else (1 if "hardware" in tags_of(s) or "wearables" in tags_of(s) else 0),
        "tech": True,
    },
    "growth_edtech": {
        "profile": {"name": "Sara Growth", "skills": ["Growth Marketing", "Data Analysis", "SQL"],
                    "experience": [{"company": "Unacademy", "title": "Growth Associate", "description": "Ran acquisition campaigns and funnel analysis for exam-prep courses."}],
                    "target_roles": ["Growth / Marketing"], "preferred_industries": ["EdTech"], "interests": ["education", "careers"],
                    "preferred_locations": ["Delhi NCR", "Mumbai"]},
        "label": lambda s: 2 if s.industry == "EdTech" else (1 if s.industry == "Consumer Tech" or "careers" in tags_of(s) else 0),
        "tech": False,
    },
}


def ensure(db, key: str, data: dict) -> CandidateProfile:
    email = f"bench-{key}@example.org"
    user = db.query(User).filter_by(email=email).one_or_none()
    if user is None:
        user = User(email=email, password_hash="!", full_name=data["name"])
        db.add(user)
        db.flush()
    prof = db.query(CandidateProfile).filter_by(user_id=user.id).one_or_none() or CandidateProfile(user_id=user.id)
    defaults = {"education": [], "experience": [], "projects": [], "skills": [], "interests": [], "target_roles": [],
                "preferred_industries": [], "preferred_locations": [], "activities": [], "hometown": "", "name": data["name"]}
    for k, v in {**defaults, **data}.items():
        setattr(prof, k, v)
    db.add(prof)
    db.commit()
    return prof


def ndcg(gains: list[int], k: int = 10) -> float:
    dcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(gains[:k]))
    ideal = sorted(gains, reverse=True)
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal[:k]))
    return dcg / idcg if idcg else 0.0


def evaluate(db) -> dict:
    get_settings().llm_providers = ""  # matching never calls an LLM; embeddings use Ollama if running
    all_startups = db.query(Startup).all()
    out = {}
    for key, spec in PERSONAS.items():
        prof = ensure(db, key, spec["profile"])
        matching.compute_recommendations(db, prof)
        rows = (db.query(MatchResult).filter_by(user_id=prof.user_id).all())
        ordered = matching.order_results(rows) if hasattr(matching, "order_results") else sorted(rows, key=lambda r: -r.score)
        labels = {s.id: spec["label"](s) for s in all_startups}
        founders = [db.get(Founder, r.founder_id) for r in ordered]
        top = founders[:10]
        seen, startup_gains = set(), []
        for f in founders:
            if f.startup_id not in seen:
                seen.add(f.startup_id)
                startup_gains.append(labels[f.startup_id])
        first_rel = next((i for i, f in enumerate(founders) if labels[f.startup_id] == 2), None)
        title_re = TECH_TITLES if spec["tech"] else BIZ_TITLES
        # startup-level precision, normalised by what the database makes attainable
        distinct, seen2 = [], set()
        for f in founders:
            if f.startup_id not in seen2:
                seen2.add(f.startup_id)
                distinct.append(f)
        n_rel = sum(1 for v in labels.values() if v == 2)
        top_startups = distinct[:10]
        sp = sum(labels[f.startup_id] == 2 for f in top_startups) / max(1, min(10, n_rel))
        # best-contact rate: is the first-listed founder of each top startup the best-titled one available?
        def fit(f):
            return 1 if title_re.search(f.designation) else 0
        best_contact = sum(fit(f) >= max(fit(c) for c in f.startup.founders) for f in top_startups) / max(1, len(top_startups))
        out[key] = {
            "ndcg@10": round(ndcg(startup_gains + [0] * 0, 10) if startup_gains else 0, 3),
            "p@10": round(sum(labels[f.startup_id] == 2 for f in top) / 10, 2),
            "mrr": round(1 / (first_rel + 1), 3) if first_rel is not None else 0.0,
            "diversity@10": len({f.startup_id for f in top}),
            "contact_fit@10": round(sum(bool(title_re.search(f.designation)) for f in top) / 10, 2),
            "startup_precision@10": round(sp, 2),
            "best_contact_rate": round(best_contact, 2),
            "top5": [f"{f.startup.name} / {f.full_name} ({f.designation})" for f in top[:5]],
        }
        db.commit()
    keys = ["ndcg@10", "p@10", "mrr", "diversity@10", "contact_fit@10", "startup_precision@10", "best_contact_rate"]
    out["_mean"] = {k: round(sum(v[k] for n, v in out.items() if not n.startswith("_")) / len(PERSONAS), 3) for k in keys}
    return out


if __name__ == "__main__":
    db = SessionLocal()
    res = evaluate(db)
    for name, r in res.items():
        print(f"{name:18s}", {k: v for k, v in r.items() if k != "top5"})
        for t in r.get("top5", []):
            print("      ", t)
    if "--json" in sys.argv:
        path = sys.argv[sys.argv.index("--json") + 1]
        with open(path, "w") as fh:
            json.dump(res, fh, indent=2)
        print("wrote", path)
