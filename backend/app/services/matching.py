"""Hybrid founder-matching engine.

Final = 0.35*Skill + 0.25*Industry + 0.20*Role + 0.20*Experience + CommonalityBonus(<=10)
Every component is on a 0-100 scale. Nothing is random; every number can be traced
back to a set overlap or a similarity score, and each one produces a factual reason.

Semantic similarity uses local embeddings (Ollama `nomic-embed-text`) when available
and TF-IDF cosine (scikit-learn) otherwise. Raw cosines are min-max normalised across
the founder pool so both methods land on the same 0-1 scale.
"""
import hashlib
import logging
from dataclasses import dataclass, field

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy.orm import Session, joinedload

from app.models import CandidateProfile, Founder, MatchResult
from app.services import llm
from app.utils.taxonomy import (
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

    @property
    def total(self) -> float:
        base = (WEIGHTS["skill"] * self.skill + WEIGHTS["industry"] * self.industry
                + WEIGHTS["role"] * self.role + WEIGHTS["experience"] * self.experience)
        return round(min(100.0, base + self.bonus), 1)


def _fmt_list(items: list[str], n: int = 3) -> str:
    items = items[:n]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def find_commonalities(p: CandidateProfile, f: Founder) -> list[str]:
    out = []
    for edu in p.education or []:
        inst = edu.get("institution", "")
        for fe in f.education or []:
            if inst and same_org(inst, fe):
                out.append(f"You both studied at {fe}")
                break
    for exp in p.experience or []:
        comp = exp.get("company", "")
        if not comp:
            continue
        # Strongest tie of all: the candidate has worked at the founder's own startup.
        if same_org(comp, f.startup.name):
            out.insert(0, f"You've worked at {f.startup.name}, the company {f.full_name.split()[0]} co-founded")
            continue
        for fc in f.previous_companies or []:
            if same_org(comp, fc):
                out.append(f"You both have worked at {fc}")
                break
    return list(dict.fromkeys(out))


def score_founder(p: CandidateProfile, f: Founder, cand_skills: set[str], sem_skill: float,
                  sem_exp: float, sem_interest: float) -> Scored:
    s = f.startup
    fskills = founder_skill_set(f)
    reasons: list[str] = []

    # 1) Skill similarity: 70% explicit overlap, 30% semantic
    overlap = sorted(cand_skills & fskills, key=lambda x: (x not in (s.technologies or []), x))
    denom = max(4, min(len(fskills), 8))
    kw = min(1.0, len(overlap) / denom)
    skill = 100 * (0.7 * kw + 0.3 * sem_skill)
    if overlap:
        reasons.append(f"Skill overlap with {s.name}'s stack and focus: {_fmt_list(overlap, 4)}.")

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
    commonalities = find_commonalities(p, f)
    bonus = min(MAX_BONUS, 6.0 * len(commonalities))
    locs = {normalise_city(x) for x in p.preferred_locations or []}
    hq = normalise_city(s.headquarters.split(",")[0]) if s.headquarters else ""
    if locs and hq in locs:
        bonus = min(MAX_BONUS, bonus + 3.0)
        reasons.append(f"Headquartered in {hq}, one of your preferred locations.")
    reasons = commonalities + reasons

    return Scored(
        founder=f, skill=round(skill, 1), industry=round(industry, 1), role=round(role, 1),
        experience=round(experience, 1), bonus=round(bonus, 1), reasons=reasons[:5],
        commonalities=commonalities, matched_skills=overlap[:8],
    )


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

    db.query(MatchResult).filter_by(user_id=profile.user_id).delete()
    rows = []
    for i, f in enumerate(founders):
        sc = score_founder(profile, f, cand_skills, float(sem_skill[i]), float(sem_exp[i]), float(sem_int[i]))
        if not sc.reasons:
            sc.reasons = [f"General fit based on {f.startup.name}'s description; no strong overlap found."]
        rows.append(MatchResult(
            user_id=profile.user_id, founder_id=f.id, score=sc.total,
            components={"skill": sc.skill, "industry": sc.industry, "role": sc.role,
                        "experience": sc.experience, "commonality_bonus": sc.bonus},
            reasons=sc.reasons, commonalities=sc.commonalities, matched_skills=sc.matched_skills,
            semantic_method=method,
        ))
    db.add_all(rows)
    db.commit()
    log.info("Computed %d matches for user %s using %s", len(rows), profile.user_id, method)
    return rows, method


_ = INDUSTRIES  # re-exported for API filter options
