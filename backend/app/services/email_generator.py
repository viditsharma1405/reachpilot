"""Personalised cold-email generation with hallucination guards.

1. Build a numbered FACT SHEET from the candidate profile, the founder/startup record
   and the matching engine's commonalities. This is the only material the email may use.
2. If a local LLM is available, ask it to write the email from the fact sheet only.
3. Validate the draft: length, banned clichés, and a proper-noun/number check — every
   capitalised term or number in the email must appear in the fact sheet. If the
   check fails we retry once with the violations listed, then fall back.
4. Fallback: a deterministic composer that assembles the email from the same facts,
   so a draft is always available and always true.
"""
import logging
import re
import zlib
from dataclasses import dataclass, field

from pydantic import BaseModel, Field, ValidationError

from app.models import CandidateProfile, Founder, MatchResult
from app.services import llm
from app.utils.taxonomy import canonical_skills, role_family, skills_in_text

log = logging.getLogger(__name__)

# Claims about the sender's own past behaviour that no fact sheet can support. A real user may well
# have followed the company; if so they can add it themselves while editing. The generator must not.
UNVERIFIABLE_CLAIMS = [
    "i've been following", "i have been following", "i follow what", "i follow your", "been following your",
    "big fan", "huge fan", "long admired", "always admired", "i admire", "i've admired", "i read your",
    "i loved your", "i've been using", "i have been using", "i use your", "i've used your", "i have used your",
    "i was inspired by your", "your talk at", "your recent post",
]

BANNED_PHRASES = [
    "i hope this email finds you well", "i hope this finds you well", "i am writing to", "i'm writing to",
    "esteemed", "synergy", "delve", "thrilled", "game-changer", "game changer", "revolutioniz",
    "cutting-edge", "cutting edge", "passionate about", "i am confident that", "dear sir",
    "to whom it may concern", "leverage my", "in today's fast-paced", "rockstar", "ninja",
    "testament to", "tapestry", "i came across your profile",
]

# Words that may be capitalised in an email without being a "fact".
COMMON_CAPS = {
    "hi", "hello", "hey", "dear", "i", "i'm", "i've", "i'd", "i'll", "thanks", "thank", "best", "regards", "cheers",
    "warm", "sincerely", "would", "could", "can", "my", "your", "you", "we", "our", "the", "a", "an", "it", "its",
    "this", "that", "these", "if", "at", "in", "on", "as", "and", "or", "but", "so", "also", "recently",
    "currently", "while", "when", "what", "since", "happy", "looking", "open", "let", "please", "p.s", "ps",
    "monday", "tuesday", "wednesday", "thursday", "friday", "next", "week", "minute", "minutes", "quick",
    "india", "indian", "linkedin", "github", "email", "ai", "ml", "api", "apis", "saas", "b2b", "llm", "llms",
    "re", "subject", "outside", "beyond", "both", "one", "two", "fifteen", "twenty", "for", "with", "from",
    "having", "being", "given", "after", "over", "here", "there", "right", "any", "even", "really", "just",
    "how", "why", "which", "who", "is", "are", "was", "be", "do", "did", "not", "no", "yes", "all", "more",
    "most", "some", "much", "very", "also,", "fellow", "alum", "alumni", "team", "role", "roles", "internship",
    "opportunities", "opportunity", "chat", "call", "coffee", "worth", "keen", "excited", "glad", "love",
}

MIN_WORDS, MAX_WORDS = 60, 170


class EmailDraft(BaseModel):
    subject: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=40, max_length=2500)
    personalization: list[str] = Field(default_factory=list)


@dataclass
class FactSheet:
    candidate: dict
    founder: dict
    commonalities: list[str]
    matched_skills: list[str]
    reasons: list[str]
    objective: str
    lines: list[str] = field(default_factory=list)

    def text(self) -> str:
        return "\n".join(f"[{i + 1}] {line}" for i, line in enumerate(self.lines))


def _first_name(full: str) -> str:
    return (full or "").strip().split(" ")[0] or "there"


def _first_sentence(text: str, max_words: int = 22) -> str:
    sent = re.split(r"(?<=[.!?])\s", (text or "").strip())[0].rstrip(".")
    words = sent.split()
    return " ".join(words[:max_words]) + ("…" if len(words) > max_words else "")


def _lower_first(s: str) -> str:
    return s[:1].lower() + s[1:] if s and not s[:2].isupper() else s


def _pick_project(profile: CandidateProfile, fskills: set[str]) -> dict | None:
    best, best_hits = None, -1
    for proj in profile.projects or []:
        techs = set(canonical_skills(proj.get("technologies", []) + skills_in_text(proj.get("description", ""))))
        hits = len(techs & fskills)
        if hits > best_hits:
            best, best_hits = proj, hits
    return best


def _best_role(roles: list[str], startup) -> str | None:
    """Pick the candidate's target role that best fits this startup (not just the first one)."""
    from app.utils.taxonomy import ROLE_FAMILIES

    best, best_fit = None, -1.0
    for r in roles:
        fam = role_family(r)
        fit = 0.0
        if fam:
            spec = ROLE_FAMILIES[fam]
            tech = set(startup.technologies or []) | set(startup.tags or [])
            fit = len(set(spec["skills"]) & tech) + (2 if startup.industry in spec["industries"] else 0)
        if fit > best_fit:
            best, best_fit = r, fit
    return best


def build_fact_sheet(profile: CandidateProfile, founder: Founder, match: MatchResult | None,
                     objective: str | None) -> FactSheet:
    s = founder.startup
    from app.services.matching import founder_skill_set  # local import avoids a cycle

    fskills = founder_skill_set(founder)
    edu = (profile.education or [None])[0]
    exp = (profile.experience or [None])[0]
    proj = _pick_project(profile, fskills)
    target_role = _best_role(profile.target_roles or [], s) or "engineering"
    matched = list(match.matched_skills) if match else sorted(fskills & set(canonical_skills(profile.skills or [])))
    commonalities = list(match.commonalities) if match else []
    reasons = list(match.reasons) if match else []
    goal = (objective or profile.outreach_goal or f"explore {target_role} opportunities").strip()

    cand = {
        "name": profile.name or "",
        "first_name": _first_name(profile.name),
        "education": edu,
        "experience": exp,
        "project": proj,
        "target_role": target_role,
        "skills": profile.skills or [],
        "linkedin": profile.linkedin_url,
        "github": profile.github_url,
        "interests": profile.interests or [],
        "industries": profile.preferred_industries or [],
    }
    fnd = {
        "name": founder.full_name, "first_name": _first_name(founder.full_name),
        "designation": founder.designation, "company": s.name, "description": s.description,
        "industry": s.industry, "tags": s.tags or [], "technologies": s.technologies or [],
        "background": founder.background, "hq": s.headquarters,
    }

    lines = [f"Candidate name: {cand['name']}"]
    if edu:
        lines.append(f"Candidate education: {edu.get('degree', '')} {('in ' + edu['field']) if edu.get('field') else ''} at {edu.get('institution', '')} ({edu.get('end_year', '')})".replace("  ", " "))
    if exp:
        lines.append(f"Candidate experience: {exp.get('title', '')} at {exp.get('company', '')}. {_first_sentence(exp.get('description', ''))}")
    for p in (profile.projects or [])[:3]:
        lines.append(f"Candidate project: {p.get('name')} — {_first_sentence(p.get('description', ''))} (tech: {', '.join(p.get('technologies', []))})")
    if cand["skills"]:
        lines.append(f"Candidate skills: {', '.join(cand['skills'][:12])}")
    if cand["interests"] or cand["industries"]:
        lines.append(f"Candidate interests: {', '.join((cand['interests'] + cand['industries'])[:8])}")
    lines.append(f"Candidate goal: {goal}; target role: {target_role}")
    lines.append(f"Recipient: {founder.full_name}, {founder.designation} of {s.name}")
    lines.append(f"Company: {s.name} — {s.description}")
    lines.append(f"Company industry/focus: {s.industry}; {', '.join(s.tags or [])}")
    if s.technologies:
        lines.append(f"Company technology (public): {', '.join(s.technologies)}")
    if founder.background:
        lines.append(f"Founder background (public): {founder.background}")
    if matched:
        lines.append(f"Overlapping skills: {', '.join(matched)}")
    for c in commonalities:
        lines.append(f"Genuine commonality: {c}")
    return FactSheet(cand, fnd, commonalities, matched, reasons, goal, lines)


# ------------------------------------------------------------------ validation
def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'’-]+\b", text))


def _fact_vocab(fs: FactSheet) -> str:
    """Fact text plus safe aliases (e.g. 'Indian Institute of Technology Madras' -> 'IIT Madras')."""
    from app.utils.taxonomy import iit_like_key

    text = " ".join(fs.lines)
    aliases = []
    for m in re.finditer(r"(Indian Institute of [A-Za-z ]+?|National Institute of Technology [A-Za-z]+|Birla Institute[A-Za-z ,]+)(?=[,(.;]|$| at| in)", text):
        key = iit_like_key(m.group(1))
        if key:
            aliases.append(key.upper().split(" ", 1)[0] + " " + key.split(" ", 1)[-1])
    return (text + " " + " ".join(aliases)).lower()


_TYPO = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "\u2011": "-", "\u2010": "-", "\u00a0": " "})


def validate_draft(draft: EmailDraft, fs: FactSheet) -> list[str]:
    # Models use typographic quotes and non-breaking hyphens; normalise so "I’m" == "I'm".
    draft = EmailDraft(subject=draft.subject.translate(_TYPO), body=draft.body.translate(_TYPO),
                       personalization=draft.personalization)
    problems = []
    body_low = draft.body.lower()
    n = word_count(draft.body)
    if n < MIN_WORDS:
        problems.append(f"too short ({n} words)")
    if n > MAX_WORDS:
        problems.append(f"too long ({n} words)")
    for phrase in BANNED_PHRASES:
        if phrase in body_low or phrase in draft.subject.lower():
            problems.append(f"uses cliché '{phrase}'")
    for phrase in UNVERIFIABLE_CLAIMS:
        if phrase in body_low.replace("’", "'"):
            problems.append(f"makes an unverifiable claim about the sender ('{phrase}')")
    if fs.founder["first_name"].lower() not in body_low:
        problems.append("does not address the founder by name")

    vocab = _fact_vocab(fs)
    unknown = set()
    token_re = re.compile(r"\b[A-Z][A-Za-z0-9.+#&'’-]*[A-Za-z0-9+#]|\b\d[\d,.%+]*\b")

    def looks_like_name(tok: str, sentence_start: bool) -> bool:
        # Numbers, acronyms (IIT) and CamelCase (AgentDesk) are always checked; an ordinary
        # Capitalised word is only a "name" when it is capitalised mid-sentence.
        if tok[0].isdigit() or sum(c.isupper() for c in tok) > 1:
            return True
        return not sentence_start

    texts = [(draft.subject, True), (draft.body, False)]
    for text, title_case in texts:
        for m in token_re.finditer(text):
            token = m.group(0)
            before = text[:m.start()].rstrip(" \t\"'“(")
            sentence_start = title_case or not before or before[-1] in ".!?:\n"
            if not looks_like_name(token, sentence_start):
                continue
            if token[0].isdigit() and re.match(r"\s*-?\s*(minutes?|mins?|hours?)\b", text[m.end():], re.I):
                continue  # "a 15-minute chat" is an ask, not a claimed fact
            t = re.sub(r"['’]s$", "", token.lower()).strip(".,'’-")
            if t in COMMON_CAPS or len(t) <= 1:
                continue
            if t not in vocab:
                unknown.add(token)
    if unknown:
        problems.append("mentions facts not in the fact sheet: " + ", ".join(sorted(unknown)[:8]))
    return problems


# ------------------------------------------------------------------ LLM path
SYSTEM_PROMPT = (
    "You write short, honest cold emails from a job seeker to a startup founder in India. "
    "You may ONLY use the numbered facts provided. Do not claim the sender has followed, used, read or "
    "admired the company's work. Never invent achievements, metrics, "
    "relationships, shared experiences, mutual friends, or knowledge of the company beyond the facts. "
    "If there is no genuine commonality listed, do not imply one — just explain relevance honestly. "
    "Sound like a thoughtful human: plain words, no clichés, no flattery, no exclamation marks. Output JSON only."
)

USER_PROMPT = """FACTS:
{facts}

Write a cold email from the candidate to {founder_first} ({designation}, {company}).
Tone: {tone}. Goal: {goal}.
Requirements:
- 80 to 130 words in the body. Start with "Hi {founder_first},".
- Sentence 1: who the candidate is (from facts).
- Connect a SPECIFIC candidate project/experience to what {company} does.
- Mention a genuine commonality ONLY if one is listed under "Genuine commonality".
- One clear, low-friction ask (a short call, or pointer to the right person).
- Use 3-4 short paragraphs separated by blank lines. Sign off with the candidate's first name.
- Subject: under 9 words, specific, no clickbait.
Return JSON: {{"subject": str, "body": str, "personalization": [short notes on which facts you used and why]}}
{feedback}"""


def _call_model(fs: FactSheet, tone: str, feedback: str) -> dict:
    return llm.generate_json(
        USER_PROMPT.format(
            facts=fs.text(), founder_first=fs.founder["first_name"], designation=fs.founder["designation"],
            company=fs.founder["company"], tone=tone, goal=fs.objective, feedback=feedback,
        ),
        SYSTEM_PROMPT, temperature=0.6,
    )


def _offending_terms(problems: list[str]) -> list[str] | None:
    """Terms a sentence-level repair should remove, or None if a problem can't be fixed by deletion."""
    terms: list[str] = []
    for p in problems:
        if m := re.match(r"uses cliché '(.+)'", p):
            terms.append(m.group(1))
        elif m := re.match(r"makes an unverifiable claim about the sender \('(.+)'\)", p):
            terms.append(m.group(1))
        elif p.startswith("mentions facts not in the fact sheet: "):
            terms += [t.strip() for t in p.split(": ", 1)[1].split(",") if t.strip()]
        else:
            return None  # length / greeting problems: deleting sentences won't fix them
    return terms


def repair_by_deletion(draft: EmailDraft, fs: FactSheet, problems: list[str]) -> tuple[EmailDraft, int] | None:
    """Delete (never rewrite) the sentences that contain unsupported claims, then re-check.

    Removing a sentence cannot introduce a new fact, so this is safe. Gives up if more than two
    sentences would go, or if the result fails any check (e.g. becomes too short)."""
    terms = _offending_terms(problems)
    if not terms:
        return None
    body = draft.body.translate(_TYPO)
    removed = 0
    paras = []
    for para in body.split("\n\n"):
        sentences = re.split(r"(?<=[.!?])\s+", para)
        keep = []
        for sent in sentences:
            low = sent.lower()
            bad = any((t.lower() in low) if " " in t or t.islower() else re.search(r"\b" + re.escape(t) + r"\b", sent)
                      for t in terms)
            if bad and not re.match(r"^(hi|hello|dear)\b", low):
                removed += 1
            else:
                keep.append(sent)
        if keep:
            paras.append(" ".join(keep))
    if removed == 0 or removed > 2:
        return None
    subject = draft.subject
    if any(re.search(r"\b" + re.escape(t) + r"\b", subject, re.I) for t in terms):
        subject = f"{fs.candidate.get('target_role') or 'Opportunities'} at {fs.founder['company']}"
    fixed = EmailDraft(subject=subject, body="\n\n".join(paras), personalization=draft.personalization)
    return (fixed, removed) if not validate_draft(fixed, fs) else None


def _llm_draft(fs: FactSheet, tone: str) -> tuple[EmailDraft, list[str]]:
    feedback = ""
    last_problems: list[str] = []
    for _ in range(2):
        try:
            raw = _call_model(fs, tone, feedback)
        except llm.LLMBadOutput:
            last_problems = ["model returned malformed output"]
            feedback = "Your previous answer was not valid JSON. Return only a JSON object."
            continue
        try:
            draft = EmailDraft.model_validate(raw)
        except ValidationError:
            last_problems = ["model returned malformed output"]
            feedback = "Your previous answer was not valid JSON with subject/body. Try again."
            continue
        draft.body = draft.body.replace("\\n", "\n").strip()
        if "\n\n" not in draft.body:  # small models often drop paragraph breaks
            draft.body = re.sub(r"\n", "\n\n", draft.body)
        problems = validate_draft(draft, fs)
        if not problems:
            return draft, []
        repaired = repair_by_deletion(draft, fs, problems)
        if repaired:
            fixed, n = repaired
            return fixed, [f"Removed {n} sentence{'s' if n > 1 else ''} the fact check couldn't verify ({'; '.join(problems)[:120]})."]
        last_problems = problems
        feedback = "Your previous draft was rejected because it " + "; ".join(problems) + ". Fix these issues."
    raise llm.LLMUnavailable("Draft failed validation: " + "; ".join(last_problems))


# ------------------------------------------------------------------ deterministic composer
def _status_line(c: dict) -> str:
    exp, edu = c["experience"], c["education"]
    if exp and exp.get("end", "").lower() in ("present", "current", "now", "ongoing", ""):
        if exp.get("title") and exp.get("company"):
            return f"currently {exp['title']} at {exp['company']}"
    if edu and edu.get("institution"):
        deg = edu.get("degree") or "student"
        fld = f" in {edu['field']}" if edu.get("field") and edu["field"].lower() not in deg.lower() else ""
        return f"a {deg}{fld} student at {edu['institution']}" if edu.get("end_year", "") >= "2026" or not edu.get("end_year") else f"a {deg}{fld} graduate from {edu['institution']}"
    if exp and exp.get("title") and exp.get("company"):
        return f"previously {exp['title']} at {exp['company']}"
    return "looking for my next role at an early-stage startup"


NON_STACK = {"Developer Tools", "Open Source", "Product Management", "Sales", "Growth Marketing", "UI/UX Design",
             "Data Analysis", "Payments", "Testing", "Observability"}


def _join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _a(word: str) -> str:
    """Indefinite article by sound: 'an AI/ML Engineer', 'a Backend Engineer'."""
    return "an" if re.match(r"^(AI|ML|SDE|SRE|MBA|[AEIOU]|[aeiou])", word.strip()) else "a"


def _commonality_in_email(c: str) -> str:
    """'You both studied at IIT Madras' (UI voice) -> 'we both studied at IIT Madras' (email voice)."""
    m = re.match(r"You both studied at (.+)", c)
    if m:
        return f"we're both from {m.group(1)}"
    m = re.match(r"You both have worked at (.+)", c)
    if m:
        return f"we've both worked at {m.group(1)}"
    m = re.match(r"You're both (\w+) alumni \((.+) and (.+)\)", c)
    if m:
        return f"we're both part of the {m.group(1)} network ({m.group(2)} for me, {m.group(3)} for you)"
    m = re.match(r"You're both from (.+)", c)
    if m:
        return f"we're both from {m.group(1)}"
    m = re.match(r"You both have (.+) in your background", c)
    if m:
        return f"we both have {m.group(1)} in our background"
    m = re.match(r"You've worked at (.+?), the company", c)
    if m:
        return f"I've already worked at {m.group(1)}, so I know the product from the inside"
    return _lower_first(c)


def template_draft(fs: FactSheet, tone: str) -> EmailDraft:
    c, f = fs.candidate, fs.founder
    greeting = "Hi" if tone != "formal" else "Dear"
    notes: list[str] = []

    intro = f"I'm {c['name'] or 'a job seeker'}, {_status_line(c)}."
    if fs.commonalities:
        common = _commonality_in_email(fs.commonalities[0])
        if common.startswith("I've already worked at"):
            intro = f"I'm {c['name']}, {_status_line(c)} — and {common}."
        else:
            intro = f"I'm {c['name']}, {_status_line(c)} — I noticed {common}."
        notes.append(f"Opened with a verified shared background: {fs.commonalities[0]}.")

    company_text = (f["industry"] + " " + " ".join(f["tags"]) + " " + f["description"]).lower()
    interest_hit = next((i for i in c["interests"] + c["industries"] if i.lower() in company_text), None)
    tags = sorted(f["tags"], key=lambda t: not (interest_hit and interest_hit.lower() in t.lower()))
    focus = _join(tags[:2]) if tags else f["industry"]
    v = zlib.crc32(f"{f['name']}|{tone}".encode()) % 3  # stable per founder, varies across founders
    interest_txt = interest_hit.lower() if interest_hit and interest_hit[:2] != interest_hit[:2].upper() else interest_hit
    if interest_hit:
        why = [
            f"{f['company']}'s work on {focus} caught my attention — I'm keen to work on {interest_txt}.",
            f"The area I most want to work in is {interest_txt}, which is why {f['company']}'s focus on {focus} stood out.",
            f"I'm looking for a team working on {interest_txt}, and {f['company']}'s work on {focus} is a close fit.",
        ][v]
        notes.append(f"Tied {f['company']}'s focus to your stated interest in {interest_hit}.")
    else:
        why = [
            f"{f['company']}'s work on {focus} caught my attention, and it's the kind of product I'd like to help build.",
            f"The problem {f['company']} is solving in {focus} is one I'd like to work on.",
            f"{f['company']}'s focus on {focus} is close to the kind of engineering I want to do next.",
        ][v]

    proof = ""
    proj = c["project"]
    if proj:
        desc = _first_sentence(proj.get("description", ""), 18)
        proof = ([f"A recent project: {proj['name']} — {_lower_first(desc)}.",
                  (f"Most relevant is {proj['name']}, where I {_lower_first(desc)}." if re.match(r"^[A-Z][a-z]+ed\b", desc)
                   else f"Most relevant is {proj['name']} — {_lower_first(desc)}."),
                  f"One example is {proj['name']}: {_lower_first(desc)}."][v]
                 if desc else f"A recent project of mine is {proj['name']}.")
        notes.append(f"Highlighted your project '{proj['name']}' as proof of relevant work.")
    elif c["experience"] and c["experience"].get("company"):
        e = c["experience"]
        did = _lower_first(_first_sentence(e.get("description", ""), 16))
        proof = f"As {e.get('title') or 'part of the team'} at {e['company']}, I {did}." if did else f"I worked as {e.get('title') or 'part of the team'} at {e['company']}."
        notes.append(f"Highlighted your experience at {e['company']}.")
    stack = [s for s in fs.matched_skills if s not in NON_STACK][:3]
    if stack:
        proof += f" I work with {_join(stack)}, which overlaps with what your team builds."
        notes.append(f"Mentioned overlapping skills: {_join(stack)}.")

    role = c["target_role"]
    ask = [
        f"I'd love to explore {role} opportunities at {f['company']}. Would you be open to a 15-minute chat, "
        f"or could you point me to the right person on your team?",
        f"Is there room for {_a(role)} {role} on your team? If you're open to it, I'd value a short call — or a pointer "
        f"to whoever is hiring.",
        f"I'm hoping to join {f['company']} as {_a(role)} {role}. Could we find 15 minutes to talk, or is there someone "
        f"else I should reach out to?",
    ][v]
    links = "\n".join(x for x in (c["linkedin"], c["github"]) if x)
    sign = {"warm": "Thanks", "direct": "Best", "formal": "Kind regards"}.get(tone, "Thanks")
    body = f"{greeting} {f['first_name']},\n\n{intro} {why}\n\n{proof.strip()}\n\n{ask}\n\n{sign},\n{c['first_name']}"
    if links:
        body += f"\n{links}"
    body = re.sub(r"\n{3,}", "\n\n", body)

    if fs.commonalities and fs.commonalities[0].startswith("You've worked at"):
        subject = f"{f['company']} alum — {role} conversation"[:110]
    elif fs.commonalities and "studied" in fs.commonalities[0]:
        subject = f"Fellow {fs.commonalities[0].split(' at ', 1)[1]} alum — {role} at {f['company']}"[:110]
    elif proj:
        subject = f"{role} at {f['company']} — built {proj['name']}"[:110]
    else:
        subject = f"{role} interest at {f['company']}"
    if not fs.commonalities:
        notes.append("No verified shared background found, so the email makes an honest relevance-based introduction.")
    return EmailDraft(subject=subject, body=body, personalization=notes)


# ------------------------------------------------------------------ public API
@dataclass
class GeneratedEmail:
    subject: str
    body: str
    personalization: list[str]
    facts_used: list[str]
    method: str
    warnings: list[str]


def generate(profile: CandidateProfile, founder: Founder, match: MatchResult | None,
             objective: str | None = None, tone: str = "warm") -> GeneratedEmail:
    fs = build_fact_sheet(profile, founder, match, objective)
    warnings: list[str] = []
    try:
        draft, repair_notes = _llm_draft(fs, tone)
        warnings += repair_notes
        method = f"llm:{llm.last_label() or 'unknown'}"
        # The model's self-reported notes are unreliable; derive them from the facts we supplied.
        draft.personalization = template_draft(fs, tone).personalization
    except llm.LLMUnavailable as exc:
        log.info("Falling back to template email: %s", exc)
        draft = template_draft(fs, tone)
        method = "template"
        msg = str(exc)
        if "validation" in msg or "malformed" in msg:
            warnings.append("The AI draft failed our fact check, so a fact-only template was used instead.")
        else:
            warnings.append("No AI provider was available — generated from a fact-only template.")
        residual = [p for p in validate_draft(draft, fs) if "too" in p]
        warnings += [f"Template {p}" for p in residual]
    return GeneratedEmail(" ".join(draft.subject.split()), draft.body.strip(), draft.personalization[:6], fs.lines, method, warnings)
