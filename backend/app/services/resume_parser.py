"""PDF resume -> structured candidate profile.

Pipeline
  1. Validate the upload (size, magic bytes, parseable, has a text layer).
  2. Extract text with PyMuPDF.
  3. Deterministic section parser (always runs, no model needed).
  4. If a local LLM is available, ask it for the same structure as JSON and validate
     it with Pydantic.
  5. Grounding filter: every institution, company, project and skill the LLM returns
     must actually appear in the resume text, otherwise it is dropped. The model can
     organise facts; it cannot add them.
"""
import logging
import re
from dataclasses import dataclass, field

import pymupdf as fitz
from pydantic import BaseModel, Field, ValidationError

from app.schemas.profile import Education, Experience, Project
from app.services import llm
from app.utils.taxonomy import canonical_skills, skills_in_text

log = logging.getLogger(__name__)

MAX_PAGES = 10
MIN_TEXT_CHARS = 80


class ResumeError(ValueError):
    """User-facing extraction error (bad file, no text layer, ...)."""


@dataclass
class ParsedResume:
    text: str
    name: str = ""
    location: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    education: list[Education] = field(default_factory=list)
    experience: list[Experience] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    interests: list[str] = field(default_factory=list)
    method: str = "heuristic"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- text extraction
LINKEDIN_RE = re.compile(r"^https?://([a-z]{2,3}\.)?(www\.)?linkedin\.com/in/([A-Za-z0-9_%-]+)", re.I)
GITHUB_RE = re.compile(r"^https?://(www\.)?github\.com/([A-Za-z0-9-]+)(/|$)", re.I)
_GITHUB_RESERVED = {"orgs", "features", "about", "topics", "settings", "login", "sponsors", "marketplace"}


def extract_link_urls(data: bytes) -> list[str]:
    """URLs from the PDF's clickable link annotations, ordered by position (page, then top-to-bottom).

    Many resume templates show only an icon or the word "LinkedIn"/"GitHub" and attach the
    real URL as a hyperlink, so the URL never appears in the text layer."""
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:
        return []
    found: list[tuple[int, float, str]] = []
    try:
        for i, page in enumerate(doc):
            for link in page.get_links():
                uri = (link.get("uri") or "").strip()
                if uri.lower().startswith(("http://", "https://", "www.", "linkedin.com", "github.com")):
                    rect = link.get("from")
                    found.append((i, rect.y0 if rect is not None else 0.0, uri))
    finally:
        doc.close()
    return [u for _, _, u in sorted(found)]


def profile_links(urls: list[str]) -> tuple[str, str]:
    """Pick (linkedin_url, github_url) from candidate URLs. Earlier (header) links win."""
    linkedin = github = ""
    for raw in urls:
        u = raw if raw.lower().startswith("http") else "https://" + raw
        if not linkedin and (m := LINKEDIN_RE.match(u)):
            linkedin = f"https://www.linkedin.com/in/{m.group(3)}"
        if not github and (m := GITHUB_RE.match(u)) and m.group(2).lower() not in _GITHUB_RESERVED:
            github = f"https://github.com/{m.group(2)}"  # profile, even if the link was to a repo
    return linkedin, github


def extract_text(data: bytes, max_bytes: int) -> str:
    if not data:
        raise ResumeError("The uploaded file is empty.")
    if len(data) > max_bytes:
        raise ResumeError(f"File is too large. Maximum size is {max_bytes // (1024 * 1024)} MB.")
    if not data.lstrip()[:5].startswith(b"%PDF"):
        raise ResumeError("This file is not a valid PDF.")
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several internal types
        raise ResumeError("The PDF could not be opened. It may be corrupted.") from exc
    try:
        if doc.needs_pass:
            raise ResumeError("The PDF is password-protected. Please upload an unlocked copy.")
        if doc.page_count > MAX_PAGES:
            raise ResumeError(f"Resume has {doc.page_count} pages; the limit is {MAX_PAGES}.")
        text = "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()
    text = text.replace(" ", " ").replace("", "•")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < MIN_TEXT_CHARS:
        raise ResumeError(
            "We couldn't find readable text in this PDF (it may be a scanned image). "
            "Please upload a text-based PDF or fill in your profile manually."
        )
    return text


# ---------------------------------------------------------------- heuristics
SECTION_PATTERNS = {
    "education": r"education|academics|academic background|educational qualifications?",
    "experience": r"(work |professional )?experience|employment|internships?|work history",
    "projects": r"(academic |personal |key |technical )?projects",
    "skills": r"(technical )?skills|technologies|tech stack|tools|skills (and|&) tools|core competencies",
    "interests": r"interests|hobbies|areas of interest",
    "other": r"achievements|awards|certifications?|publications|positions of responsibility|extra[- ]curricular|activities|leadership|summary|objective|profile|about me|languages|coursework|relevant coursework|honors",
}

DATE_RANGE = re.compile(
    r"((jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*'?\d{2,4}|\d{1,2}/\d{4}|\b(19|20)\d{2}\b)"
    r"\s*(–|-|—|to)\s*"
    r"((jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*'?\d{2,4}|\d{1,2}/\d{4}|\b(19|20)\d{2}\b|present|current|now|ongoing)",
    re.I,
)
YEAR = re.compile(r"\b(19|20)\d{2}\b")
DEGREE = re.compile(
    r"\b(b\.?\s?tech|m\.?\s?tech|b\.?\s?e\.?|m\.?\s?e\.?|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|bba|b\.?\s?com|ph\.?\s?d|bachelor[a-z]*|master[a-z]*|dual degree|integrated m\.?\s?tech|diploma|class (x|xii|10|12)|higher secondary|senior secondary|cbse|icse|hsc|ssc)\b",
    re.I,
)
INSTITUTION = re.compile(r"\b(university|institute|college|school|iit|nit|iiit|bits|iim|academy|vidyalaya)\b", re.I)
BULLET = re.compile(r"^\s*([•●▪◦\-–*·➢►✓❖■□\uf0a7\uf0d8]|\?(?=\s)|\d+\.)\s*")


def _is_heading(line: str) -> str | None:
    clean = re.sub(r"[^A-Za-z &/-]", "", line).strip()
    if not clean or len(clean) > 40 or len(clean.split()) > 5:
        return None
    for key, pat in SECTION_PATTERNS.items():
        if re.fullmatch(pat, clean, re.I):
            return key
    return None


def _split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        h = _is_heading(line)
        if h:
            current = h
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return sections


def _group_entries(lines: list[str]) -> list[tuple[list[str], list[str]]]:
    """Group a section into (header_lines, bullet_lines) blocks."""
    entries: list[tuple[list[str], list[str]]] = []
    for line in lines:
        is_bullet = bool(BULLET.match(line))
        if is_bullet or (entries and entries[-1][1] and line[:1].islower()):
            if not entries:
                entries.append(([], []))
            entries[-1][1].append(BULLET.sub("", line))
        else:
            if not entries or entries[-1][1] or len(entries[-1][0]) >= 3:
                entries.append(([line], []))
            else:
                entries[-1][0].append(line)
    return entries


def _split_header(header: str) -> list[str]:
    header = DATE_RANGE.sub(" ", header)
    parts = re.split(r"\s+[|•·]\s+|\s+[–—-]\s+|,\s+|\s{2,}|\s+at\s+", header)
    return [p.strip(" ,|") for p in parts if p.strip(" ,|") and not YEAR.fullmatch(p.strip())]


def _dates(text: str) -> tuple[str, str]:
    m = DATE_RANGE.search(text)
    if m:
        return m.group(1).strip(), m.group(5).strip()
    years = YEAR.findall(text)
    full = re.findall(r"\b(?:19|20)\d{2}\b", text)
    if len(full) >= 2:
        return full[0], full[1]
    if full:
        return "", full[0]
    return "", ""


TITLE_WORDS = re.compile(
    r"\b(intern|engineer|developer|analyst|manager|lead|associate|scientist|researcher|designer|consultant|founder|co-founder|head|director|assistant|fellow|member|trainee|architect|specialist|executive)\b",
    re.I,
)


def _parse_experience(lines: list[str]) -> list[Experience]:
    out = []
    for headers, bullets in _group_entries(lines):
        if not headers:
            continue
        head = " | ".join(headers)
        parts = _split_header(head)
        if not parts:
            continue
        title = next((p for p in parts if TITLE_WORDS.search(p)), "")
        company = next((p for p in parts if p != title and not DATE_RANGE.search(p) and len(p) > 1), parts[0])
        start, end = _dates(head)
        out.append(Experience(company=company[:200], title=title[:200], start=start, end=end,
                              description=" ".join(bullets)[:1500]))
    return out[:15]


def _parse_education(lines: list[str]) -> list[Education]:
    out: list[Education] = []
    for headers, bullets in _group_entries(lines):
        block = " | ".join(headers + bullets)
        inst = ""
        for part in _split_header(block) + headers:
            if INSTITUTION.search(part):
                inst = part
                break
        if not inst:
            continue
        deg_m = DEGREE.search(block)
        degree = ""
        field_ = ""
        if deg_m:
            seg = next((p for p in re.split(r"\s+[|]\s+|,\s+", block) if deg_m.group(0) in p), deg_m.group(0))
            degree = DATE_RANGE.sub("", seg).strip(" ,|")[:200]
            fm = re.search(r"\b(in|of)\s+([A-Z][A-Za-z &]+)", seg)
            if fm:
                field_ = fm.group(2).strip()
        start, end = _dates(block)
        out.append(Education(institution=DATE_RANGE.sub("", inst).strip(" ,|")[:200], degree=degree,
                             field=field_, start_year=start, end_year=end))
    return out[:8]


def _parse_projects(lines: list[str]) -> list[Project]:
    out = []
    for headers, bullets in _group_entries(lines):
        if not headers:
            continue
        name = _split_header(headers[0])
        name_s = (name[0] if name else headers[0])[:120]
        desc = " ".join(bullets + headers[1:])
        techs = skills_in_text(" ".join(headers) + " " + desc, strict=True)
        out.append(Project(name=name_s, description=desc[:1500], technologies=techs[:15]))
    return out[:15]


def _parse_list(lines: list[str]) -> list[str]:
    items: list[str] = []
    for line in lines:
        line = BULLET.sub("", line)
        if ":" in line:
            line = line.split(":", 1)[1]
        items.extend(p.strip(" .") for p in re.split(r",|;|\||•", line))
    return [i for i in items if 1 < len(i) <= 60][:30]


def heuristic_parse(text: str) -> ParsedResume:
    sections = _split_sections(text)
    pr = ParsedResume(text=text)
    header = sections.get("header", [])
    for line in header[:5]:
        if re.fullmatch(r"[A-Za-z][A-Za-z.' -]{2,50}", line) and 1 < len(line.split()) <= 4:
            pr.name = line.title() if line.isupper() else line
            break
    text_urls = re.findall(r"(?:https?://)?(?:[a-z]{2,3}\.)?(?:www\.)?(?:linkedin\.com/in/[A-Za-z0-9_%-]+|github\.com/[A-Za-z0-9-]+)", text, re.I)
    pr.linkedin_url, pr.github_url = profile_links(text_urls)

    pr.education = _parse_education(sections.get("education", []))
    pr.experience = _parse_experience(sections.get("experience", []))
    pr.projects = _parse_projects(sections.get("projects", []))

    skill_lines = sections.get("skills", [])
    skills = skills_in_text(" , ".join(skill_lines), strict=False) if skill_lines else []
    skills += skills_in_text(text, strict=True)
    pr.skills = canonical_skills(skills)
    pr.interests = _parse_list(sections.get("interests", []))[:15]
    if not pr.education:
        pr.warnings.append("No education section detected — please add it manually.")
    if not pr.experience:
        pr.warnings.append("No work experience detected — add internships or roles if you have any.")
    return pr


# ---------------------------------------------------------------- LLM extraction
class _LLMResume(BaseModel):
    name: str = ""
    location: str = ""
    education: list[Education] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)


LLM_SYSTEM = (
    "You extract structured data from resumes. Copy facts exactly as written. "
    "Never infer, guess, embellish or add anything not present in the text. "
    "If a field is absent, return an empty string or empty list. Output JSON only."
)

LLM_PROMPT = """Extract this resume into JSON with exactly these keys:
{{"name": str, "location": str,
 "education": [{{"institution": str, "degree": str, "field": str, "start_year": str, "end_year": str}}],
 "experience": [{{"company": str, "title": str, "start": str, "end": str, "description": str}}],
 "projects": [{{"name": str, "description": str, "technologies": [str]}}],
 "skills": [str], "interests": [str]}}
Keep descriptions to one or two sentences using the resume's own words.

RESUME:
<<<
{text}
>>>"""


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _grounded(value: str, text_norm: str) -> bool:
    """True if the value (or its most distinctive token run) appears in the resume."""
    v = _norm(value)
    if not v:
        return False
    if v in text_norm:
        return True
    tokens = [t for t in re.findall(r"[a-z0-9]+", value.lower()) if len(t) > 2]
    if not tokens:
        return False
    hits = sum(1 for t in tokens if t in text_norm)
    return hits / len(tokens) >= 0.7


def llm_parse(text: str) -> tuple[_LLMResume, list[str]]:
    raw = llm.generate_json(LLM_PROMPT.format(text=text[:7000]), LLM_SYSTEM, temperature=0.0)
    try:
        parsed = _LLMResume.model_validate(raw)
    except ValidationError as exc:
        raise llm.LLMUnavailable(f"Model output failed validation: {exc.error_count()} errors") from exc

    tn = _norm(text)
    dropped: list[str] = []
    parsed.education = [e for e in parsed.education if _grounded(e.institution, tn) or dropped.append(e.institution)]
    parsed.experience = [e for e in parsed.experience if _grounded(e.company, tn) or dropped.append(e.company)]
    parsed.projects = [p for p in parsed.projects if _grounded(p.name, tn) or dropped.append(p.name)]
    low = text.lower()
    grounded_skills = []
    for s in parsed.skills:
        if s.strip() and (s.lower() in low or _grounded(s, tn)):
            grounded_skills.append(s)
        else:
            dropped.append(s)
    parsed.skills = canonical_skills(grounded_skills)
    parsed.interests = [i for i in parsed.interests if _grounded(i, tn)]
    if parsed.name and not _grounded(parsed.name, tn):
        parsed.name = ""
    for p in parsed.projects:
        p.technologies = canonical_skills([t for t in p.technologies if t.lower() in low])
    return parsed, [d for d in dropped if d]


def parse_resume(data: bytes, max_bytes: int, use_llm: bool = True) -> ParsedResume:
    text = extract_text(data, max_bytes)
    result = heuristic_parse(text)
    # Hyperlinks behind "LinkedIn"/"GitHub" labels or icons take priority over URLs typed in the text.
    link_li, link_gh = profile_links(extract_link_urls(data))
    result.linkedin_url = link_li or result.linkedin_url
    result.github_url = link_gh or result.github_url
    if not use_llm:
        return result
    try:
        parsed, dropped = llm_parse(text)
    except llm.LLMUnavailable as exc:
        log.info("LLM extraction skipped: %s", exc)
        result.warnings.append("No AI provider available — used rule-based extraction. Please review the fields.")
        return result

    result.method = f"llm:{llm.last_label() or 'unknown'}+grounding"
    result.name = parsed.name or result.name
    result.location = parsed.location
    if parsed.education:
        result.education = parsed.education
    if parsed.experience:
        result.experience = parsed.experience
    if parsed.projects:
        result.projects = parsed.projects
    result.skills = canonical_skills(parsed.skills + result.skills)
    result.interests = parsed.interests or result.interests
    result.warnings = [w for w in result.warnings if not (
        ("education" in w and result.education) or ("experience" in w and result.experience))]
    if dropped:
        result.warnings.append(
            f"Discarded {len(dropped)} AI-suggested item(s) not found in your resume text: "
            + ", ".join(dropped[:5])
        )
    return result
