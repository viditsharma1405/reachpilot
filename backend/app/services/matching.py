"""Hybrid founder-matching engine.

Final = 0.35*Skill + 0.25*Industry + 0.20*Role + 0.20*Experience + CommonalityBonus(<=10)
Every component is on a 0-100 scale. Nothing is random; every number can be traced
back to a set overlap or a similarity score, and each one produces a factual reason.

Semantic similarity uses local embeddings (Ollama `nomic-embed-text`) when available
and TF-IDF cosine (scikit-learn) otherwise. Raw cosines are min-max normalised across
the founder pool so both methods land on the same 0-1 scale.
"""
import hashlib
import re
import logging
from dataclasses import dataclass, field

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy.orm import Session, joinedload

from app.models import CandidateProfile, Founder, MatchResult
from app.services import llm
from app.utils.taxonomy import (
    iit_like_key,
    INDUSTRIES,
    ROLE_FAMILIES,
    canonical_skills,
    industries_for_terms,
    normalise_city,
    role_family,
    same_org,
    skills_in_text,
)

log = logging.getLogger(__name__)

WEIGHTS = {"skill": 0.35, "industry": 0.25, "role": 0.20, "experience": 0.20}
# Non-engineering candidates (PM, design, growth, founder's office) aren't defined by a tech stack,
# so tech-skill overlap counts for less and domain interest / role fit for more.
WEIGHTS_NON_TECH = {"skill": 0.20, "industry": 0.30, "role": 0.25, "experience": 0.25}
NON_TECH_FAMILIES = {"Product Manager", "Product Designer", "Founder's Office / Generalist", "Growth / Marketing"}


# Related skills earn half credit: someone strong in React can pick up Next.js quickly, etc.
RELATED_SKILLS: dict[str, set[str]] = {
    "React": {"Next.js", "React Native", "JavaScript", "TypeScript", "Vue", "Angular"},
    "Next.js": {"React"}, "Vue": {"React", "Angular"}, "Angular": {"React", "Vue"},
    "React Native": {"React", "Android", "iOS", "Flutter"}, "Flutter": {"React Native", "Dart", "Android", "iOS"},
    "Android": {"Kotlin", "Java", "Flutter", "React Native"}, "iOS": {"Swift", "Flutter", "React Native"},
    "Kotlin": {"Android", "Java"}, "Swift": {"iOS"}, "Java": {"Kotlin", "Spring Boot", "Scala"},
    "Go": {"Rust", "Distributed Systems", "Microservices"}, "Rust": {"Go", "C++"}, "C++": {"C", "Rust", "Embedded Systems"},
    "C": {"C++", "Embedded Systems"}, "Embedded Systems": {"C", "C++", "Robotics"}, "Robotics": {"Embedded Systems", "Computer Vision"},
    "Python": {"FastAPI", "Django", "Flask", "Data Analysis"}, "FastAPI": {"Python", "Django", "Flask", "REST APIs"},
    "Django": {"Python", "FastAPI", "Flask"}, "Node.js": {"JavaScript", "TypeScript", "REST APIs"},
    "PostgreSQL": {"MySQL", "SQL"}, "MySQL": {"PostgreSQL", "SQL"}, "SQL": {"PostgreSQL", "MySQL", "Data Analysis"},
    "Kafka": {"Data Engineering", "Distributed Systems"}, "ClickHouse": {"Data Engineering", "SQL"},
    "Data Engineering": {"Kafka", "SQL", "ClickHouse", "Python"}, "Data Analysis": {"SQL", "Data Science", "Statistics"},
    "Data Science": {"Machine Learning", "Data Analysis", "Statistics"},
    "Machine Learning": {"Deep Learning", "Data Science", "PyTorch", "Scikit-learn"},
    "Deep Learning": {"Machine Learning", "PyTorch", "TensorFlow", "Computer Vision", "NLP"},
    "PyTorch": {"Deep Learning", "Machine Learning", "TensorFlow"}, "TensorFlow": {"Deep Learning", "PyTorch"},
    "LLMs": {"NLP", "RAG", "AI Agents", "LangChain", "Embeddings"}, "RAG": {"LLMs", "Embeddings", "LangChain"},
    "AI Agents": {"LLMs", "LangChain", "RAG"}, "LangChain": {"LLMs", "AI Agents", "RAG"}, "NLP": {"LLMs", "Speech AI"},
    "Speech AI": {"NLP", "Deep Learning"}, "Computer Vision": {"Deep Learning", "Machine Learning"},
    "MLOps": {"Kubernetes", "Docker", "Machine Learning"}, "Docker": {"Kubernetes", "Linux", "CI/CD"},
    "Kubernetes": {"Docker", "AWS", "GCP", "MLOps"}, "AWS": {"GCP", "Azure", "Kubernetes"}, "GCP": {"AWS", "Azure"},
    "Azure": {"AWS", "GCP", "C#"}, "C#": {"Azure", "Java"},
    "Distributed Systems": {"Microservices", "Kafka", "Go", "System Design"}, "Microservices": {"Distributed Systems", "REST APIs"},
    "Payments": {"Fintech"}, "Product Management": {"UI/UX Design", "Data Analysis", "Growth Marketing"},
    "Growth Marketing": {"Data Analysis", "Product Management"}, "UI/UX Design": {"Product Management"},
    "Security": {"Linux", "AWS"}, "Testing": {"CI/CD", "Developer Tools"}, "Observability": {"Kubernetes", "Distributed Systems"},
}


def skill_idf(founders: list[Founder]) -> dict[str, float]:
    """Inverse document frequency of each skill across startups: rare skills count more than common ones."""
    import math as _m
    per_startup: dict[int, set[str]] = {}
    for f in founders:
        per_startup.setdefault(f.startup_id, set()).update(founder_skill_set(f))
    n = len(per_startup)
    df: dict[str, int] = {}
    for skills in per_startup.values():
        for sk in skills:
            df[sk] = df.get(sk, 0) + 1
    return {sk: 1.0 + _m.log((n + 1) / (c + 1)) for sk, c in df.items()}


_TECH_TITLE = re.compile(r"\b(cto|technology|technical|engineering|architect|chief scientist)\b", re.I)
_PRODUCT_TITLE = re.compile(r"\b(cpo|product)\b", re.I)
_BIZ_TITLE = re.compile(r"\b(ceo|coo|operating|md|managing|cmo|marketing|growth|chairman)\b", re.I)


def contact_fit(designation: str, non_tech: bool) -> float:
    """How suitable this founder is as the *first* contact for this candidate (0-1)."""
    d = designation or ""
    if non_tech:
        if _PRODUCT_TITLE.search(d) or re.search(r"\bceo\b", d, re.I):
            return 1.0
        if _BIZ_TITLE.search(d):
            return 0.85
        return 0.5 if _TECH_TITLE.search(d) else 0.65
    if _TECH_TITLE.search(d):
        return 1.0
    if re.search(r"\b(ceo|founder)\b", d, re.I) and not re.search(r"\b(coo|cmo|operating|marketing)\b", d, re.I):
        return 0.7 if re.search(r"\bceo\b", d, re.I) else 0.6
    return 0.4  # COO / CMO / MD: usually not the engineering conversation


def order_results(rows: list) -> list:
    """Company-diverse ordering: each startup's best founder first (by score), then the other co-founders.
    Mirrors how a person actually reaches out: one founder per company, the most relevant one."""
    best: dict[int, object] = {}
    # Within a startup, prefer the co-founder who is the right first contact (score + contact-fit nudge).
    pick = lambda r: (-(r.score + 8.0 * (r.components or {}).get("contact_fit", 0.0)), r.founder_id)  # noqa: E731
    for r in sorted(rows, key=pick):
        sid = r.founder.startup_id
        if sid not in best:
            best[sid] = r
    primary = sorted(best.values(), key=lambda r: (-r.score, r.founder_id))
    primary_ids = {id(r) for r in primary}
    rest = sorted((r for r in rows if id(r) not in primary_ids), key=lambda r: (-r.score, r.founder_id))
    return primary + rest


def weights_for(p: CandidateProfile) -> dict[str, float]:
    fams = [f for f in (role_family(r) for r in p.target_roles or []) if f]
    if fams and sum(f in NON_TECH_FAMILIES for f in fams) * 2 > len(fams):
        return WEIGHTS_NON_TECH
    return WEIGHTS
MAX_BONUS = 10.0


class ProfileIncomplete(ValueError):
    pass


# ------------------------------------------------------------------ text views
def candidate_skill_set(p: CandidateProfile) -> set[str]:
    skills = list(p.skills or [])
    for proj in p.projects or []:
        skills += proj.get("technologies", [])
        skills += skills_in_text(f"{proj.get('name', '')} {proj.get('description', '')}")
    for exp in p.experience or []:
        skills += skills_in_text(f"{exp.get('title', '')} {exp.get('description', '')}")
    return set(canonical_skills(skills))


def founder_skill_set(f: Founder) -> set[str]:
    s = f.startup
    raw = list(s.technologies or []) + list(f.expertise or []) + list(s.tags or [])
    raw += skills_in_text(f"{s.description} {f.background}")
    return set(canonical_skills(raw))


def founder_doc(f: Founder) -> str:
    s = f.startup
    return (
        f"{s.name}. {s.description} Industry: {s.industry}. Focus: {', '.join(s.tags or [])}. "
        f"Technology: {', '.join(s.technologies or [])}. Founder {f.full_name}, {f.designation}. "
        f"{f.background} Expertise: {', '.join(f.expertise or [])}."
    )


def candidate_docs(p: CandidateProfile) -> dict[str, str]:
    exp = " ".join(f"{e.get('title', '')} at {e.get('company', '')}: {e.get('description', '')}" for e in p.experience or [])
    proj = " ".join(f"{pr.get('name', '')}: {pr.get('description', '')} ({', '.join(pr.get('technologies', []))})" for pr in p.projects or [])
    return {
        "skills": f"Skills: {', '.join(p.skills or [])}. Projects use {', '.join(sorted(candidate_skill_set(p)))}.",
        "experience": f"{p.headline}. {exp} {proj}".strip(),
        "interests": f"Interested in {', '.join((p.interests or []) + (p.preferred_industries or []))}. "
                     f"Target roles: {', '.join(p.target_roles or [])}. {p.outreach_goal}",
    }


# ------------------------------------------------------------------ semantics
_embed_cache: dict[str, list[float]] = {}


def _cosine_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a = a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-9)
    b = b / (np.linalg.norm(b, axis=1, keepdims=True) + 1e-9)
    return a @ b.T


def _embed_cached(texts: list[str]) -> np.ndarray:
    keys = [hashlib.sha1(t.encode()).hexdigest() for t in texts]
    missing = [t for t, k in zip(texts, keys) if k not in _embed_cache]
    if missing:
        for i in range(0, len(missing), 32):
            batch = missing[i:i + 32]
            for t, v in zip(batch, llm.embed(batch)):
                _embed_cache[hashlib.sha1(t.encode()).hexdigest()] = v
    return np.array([_embed_cache[k] for k in keys], dtype=float)


def semantic_similarity(queries: list[str], docs: list[str]) -> tuple[np.ndarray, str]:
    """Returns (len(queries) x len(docs)) cosine matrix and the method used."""
    try:
        q = _embed_cached(queries)
        d = _embed_cached(docs)
        return _cosine_matrix(q, d), "embeddings:nomic-embed-text"
    except llm.LLMUnavailable:
        pass
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, min_df=1)
    m = vec.fit_transform(docs + queries)
    d, q = m[: len(docs)], m[len(docs):]
    return (q @ d.T).toarray(), "tfidf"


def _minmax(row: np.ndarray) -> np.ndarray:
    """Rank-stable rescale of raw cosines into [0.1, 0.9].

    Min-max makes TF-IDF and embedding cosines comparable; squeezing to [0.1, 0.9]
    stops the single most similar founder from automatically getting a perfect 100."""
    lo, hi = float(row.min()), float(row.max())
    if hi - lo < 1e-9:
        return np.full_like(row, 0.5)
    return 0.1 + 0.8 * (row - lo) / (hi - lo)


# ------------------------------------------------------------------ scoring
@dataclass
class Scored:
    founder: Founder
    skill: float
    industry: float
    role: float
    experience: float
    bonus: float
    reasons: list[str] = field(default_factory=list)
    commonalities: list[str] = field(default_factory=list)
    matched_skills: list[str] = field(default_factory=list)
    weights: dict[str, float] = field(default_factory=lambda: WEIGHTS)
    contact_fit: float = 0.0

    @property
    def total(self) -> float:
        w = self.weights
        base = (w["skill"] * self.skill + w["industry"] * self.industry
                + w["role"] * self.role + w["experience"] * self.experience)
        return round(min(100.0, base + self.bonus), 1)


def _fmt_list(items: list[str], n: int = 3) -> str:
    items = items[:n]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


STRONG_TIE, NETWORK_TIE = 6.0, 2.0


def _institute_family(name: str) -> str | None:
    key = iit_like_key(name)
    return key.split(" ")[0].upper() if key else None  # "IIT", "NIT", "IIIT", "BITS", "IIM"


def find_ties(p: CandidateProfile, f: Founder) -> list[tuple[str, float]]:
    """Genuine shared background, strongest first, with its bonus weight.

    Strong (+6): same institution, same past employer, or the candidate worked at the founder's startup.
    Network (+2): different campuses of the same institute family (e.g. IIT Madras / IIT Bombay),
    a real alumni network in India but a weaker tie, so it is phrased as such."""
    strong: list[str] = []
    network: list[str] = []
    for edu in p.education or []:
        inst = edu.get("institution", "")
        if not inst:
            continue
        for fe in f.education or []:
            if same_org(inst, fe):
                strong.append(f"You both studied at {fe}")
                break
        else:
            fam = _institute_family(inst)
            other = next((fe for fe in f.education or [] if fam and _institute_family(fe) == fam), None)
            if other:
                network.append(f"You're both {fam} alumni ({_short_institute(inst)} and {other})")
    for exp in p.experience or []:
        comp = exp.get("company", "")
        if not comp:
            continue
        # Strongest tie of all: the candidate has worked at the founder's own startup.
        if same_org(comp, f.startup.name):
            strong.insert(0, f"You've worked at {f.startup.name}, the company {f.full_name.split()[0]} co-founded")
            continue
        for fc in f.previous_companies or []:
            if same_org(comp, fc):
                strong.append(f"You both have worked at {fc}")
                break
    # Mapped-style personal ties: hometown and activities (only from cited founder data)
    home = _place_tokens(getattr(p, "hometown", "") or "")
    fhome = getattr(f, "hometown", None) or ""
    if home and fhome and home & _place_tokens(fhome):
        strong.append(f"You're both from {fhome.split(',')[0].strip()}")
    cand_acts = [a for a in (getattr(p, "activities", None) or []) if a.strip()]
    for fa in getattr(f, "activities", None) or []:
        core = _activity_core(fa)
        if core and any(core <= _words(ca) for ca in cand_acts):
            strong.append(f"You both have {fa.split('(')[0].strip()} in your background")
    ties = [(t, STRONG_TIE) for t in dict.fromkeys(strong)] + [(t, NETWORK_TIE) for t in dict.fromkeys(network)]
    return ties


_GENERIC = {"team", "student", "club", "india", "indian", "the", "and", "national", "member", "of", "at", "in"}
_CITY_ALIASES = {"trichy": "tiruchirappalli", "bombay": "mumbai", "bangalore": "bengaluru", "madras": "chennai",
                 "calcutta": "kolkata", "gurgaon": "gurugram", "allahabad": "prayagraj"}


def _words(text: str) -> set[str]:
    import re as _re
    return {w for w in _re.findall(r"[a-z]+", text.lower()) if len(w) > 2}


def _place_tokens(text: str) -> set[str]:
    toks = {_CITY_ALIASES.get(w, w) for w in _words(text)}
    return toks - {"uttar", "pradesh", "tamil", "nadu", "bihar", "state", "city", "district", "india"}


def _activity_core(activity: str) -> set[str]:
    """Distinctive words of an activity, ignoring the parenthetical and generic words."""
    return _words(activity.split("(")[0]) - _GENERIC


def find_commonalities(p: CandidateProfile, f: Founder) -> list[str]:
    return [t for t, _ in find_ties(p, f)]


def _short_institute(name: str) -> str:
    key = iit_like_key(name)
    if key:
        fam, _, campus = key.partition(" ")
        return f"{fam.upper()} {campus.title()}".strip()
    return name


def score_founder(p: CandidateProfile, f: Founder, cand_skills: set[str], sem_skill: float,
                  sem_exp: float, sem_interest: float, idf: dict[str, float] | None = None) -> Scored:
    s = f.startup
    fskills = founder_skill_set(f)
    reasons: list[str] = []

    # 1) Skill similarity: 70% rarity-weighted overlap (exact + related at half credit), 30% semantic
    idf = idf or {}
    w = lambda sk: idf.get(sk, 1.0)  # noqa: E731
    overlap = sorted(cand_skills & fskills, key=lambda x: (-w(x), x))
    related = sorted(sk for sk in fskills - cand_skills if RELATED_SKILLS.get(sk, set()) & cand_skills)
    gained = sum(w(sk) for sk in overlap) + 0.5 * sum(w(sk) for sk in related)
    top_weights = sorted((w(sk) for sk in fskills), reverse=True)[:6]
    denom = max(sum(top_weights), 4.0)
    kw = min(1.0, gained / denom)
    skill = 100 * (0.7 * kw + 0.3 * sem_skill)
    if overlap:
        reasons.append(f"Skill overlap with {s.name}'s stack and focus: {_fmt_list(overlap, 4)}.")
    elif related:
        reasons.append(f"Related skills: your experience transfers to their {_fmt_list(related, 3)} work.")

    # 2) Industry interest
    wanted = industries_for_terms((p.preferred_industries or []) + (p.interests or []))
    startup_inds = {s.industry} | industries_for_terms(s.tags or [])
    if not wanted:
        industry = 40 + 30 * sem_interest
    elif s.industry in wanted:
        industry = 80 + 20 * sem_interest
        reasons.append(f"{s.name} is in {s.industry}, one of the areas you said you're interested in.")
    elif startup_inds & wanted:
        hit = sorted(startup_inds & wanted)[0]
        industry = 60 + 20 * sem_interest
        reasons.append(f"{s.name}'s work touches {hit}, which matches your interests.")
    else:
        industry = 35 * sem_interest

    # 3) Target-role relevance
    fams = [fam for fam in (role_family(r) for r in p.target_roles or []) if fam]
    role, best_role = 0.0, None
    if not fams:
        role = 50.0
    for fam in dict.fromkeys(fams):
        spec = ROLE_FAMILIES[fam]
        fam_sk = set(spec["skills"])
        sk_fit = min(1.0, len(fam_sk & fskills) / 3) if fam_sk else 0.5
        ind_fit = 1.0 if not spec["industries"] or s.industry in spec["industries"] or startup_inds & set(spec["industries"]) else 0.35
        r = 100 * (0.6 * sk_fit + 0.4 * ind_fit)
        if r > role:
            role, best_role = r, fam
    if best_role and role >= 60:
        reasons.append(f"Their product and stack suit your target role: {best_role}.")
    non_tech = bool(fams) and sum(fm in NON_TECH_FAMILIES for fm in fams) * 2 > len(fams)
    cfit = contact_fit(f.designation, non_tech)
    role = 0.7 * role + 30.0 * cfit
    if cfit >= 1.0 and fams:
        who = "product or business" if non_tech else "engineering"
        reasons.append(f"As {f.designation}, {f.full_name.split()[0]} is the right first contact for a {who} conversation.")

    # 4) Experience similarity: semantic (60%) + skills you have actually applied (40%)
    applied = set()
    best_proj, best_proj_hits = None, 0
    for proj in p.projects or []:
        techs = set(canonical_skills(proj.get("technologies", []) + skills_in_text(proj.get("description", ""))))
        hits = techs & fskills
        applied |= hits
        if len(hits) > best_proj_hits:
            best_proj, best_proj_hits = proj, len(hits)
    for exp in p.experience or []:
        applied |= set(skills_in_text(f"{exp.get('title', '')} {exp.get('description', '')}")) & fskills
    applied_fit = min(1.0, len(applied) / 3)
    experience = 100 * (0.6 * sem_exp + 0.4 * applied_fit)
    if best_proj and best_proj_hits:
        used = sorted(set(canonical_skills(best_proj.get("technologies", []) + skills_in_text(best_proj.get("description", "")))) & fskills)
        reasons.append(f"Your project “{best_proj.get('name')}” used {_fmt_list(used, 3)}, relevant to what {s.name} builds.")
    elif experience >= 60 and p.experience:
        reasons.append(f"Your experience is close to {s.name}'s domain ({s.industry}).")

    # Bonus: genuine shared background and location fit
    ties = find_ties(p, f)
    commonalities = [t for t, _ in ties]
    bonus = min(MAX_BONUS, sum(w for _, w in ties))
    locs = {normalise_city(x) for x in p.preferred_locations or []}
    hq = normalise_city(s.headquarters.split(",")[0]) if s.headquarters else ""
    if locs and hq in locs:
        bonus = min(MAX_BONUS, bonus + 3.0)
        reasons.append(f"Headquartered in {hq}, one of your preferred locations.")
    reasons = commonalities + reasons

    sc_obj = Scored(
        founder=f, skill=round(skill, 1), industry=round(industry, 1), role=round(role, 1),
        experience=round(experience, 1), bonus=round(bonus, 1), reasons=reasons[:5],
        commonalities=commonalities, matched_skills=overlap[:8],
    )
    sc_obj.contact_fit = cfit
    return sc_obj


def ensure_matchable(p: CandidateProfile) -> None:
    if not (p.skills or p.experience or p.projects or p.target_roles or p.preferred_industries or p.interests):
        raise ProfileIncomplete(
            "Your profile is empty. Upload a resume or add skills, target roles or industries first."
        )


def compute_recommendations(db: Session, profile: CandidateProfile) -> tuple[list[MatchResult], str]:
    ensure_matchable(profile)
    founders = db.query(Founder).options(joinedload(Founder.startup)).all()
    if not founders:
        return [], "none"

    docs = [founder_doc(f) for f in founders]
    cdocs = candidate_docs(profile)
    sims, method = semantic_similarity([cdocs["skills"], cdocs["experience"], cdocs["interests"]], docs)
    sem_skill, sem_exp, sem_int = (_minmax(sims[i]) for i in range(3))
    cand_skills = candidate_skill_set(profile)
    weights = weights_for(profile)
    idf = skill_idf(founders)

    db.query(MatchResult).filter_by(user_id=profile.user_id).delete()
    rows = []
    for i, f in enumerate(founders):
        sc = score_founder(profile, f, cand_skills, float(sem_skill[i]), float(sem_exp[i]), float(sem_int[i]), idf)
        sc.weights = weights
        if not sc.reasons:
            sc.reasons = [f"General fit based on {f.startup.name}'s description; no strong overlap found."]
        rows.append(MatchResult(
            user_id=profile.user_id, founder_id=f.id, score=sc.total,
            components={"skill": sc.skill, "industry": sc.industry, "role": sc.role,
                        "experience": sc.experience, "commonality_bonus": sc.bonus,
                        "contact_fit": round(sc.contact_fit, 2)},
            reasons=sc.reasons, commonalities=sc.commonalities, matched_skills=sc.matched_skills,
            semantic_method=method,
        ))
    db.add_all(rows)
    db.commit()
    log.info("Computed %d matches for user %s using %s", len(rows), profile.user_id, method)
    return rows, method


_ = INDUSTRIES  # re-exported for API filter options
