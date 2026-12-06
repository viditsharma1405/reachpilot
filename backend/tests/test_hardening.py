"""Regression tests for the issues found in the end-user / tester review."""
import pytest
from pydantic import ValidationError

from app.core import rate_limit
from app.core.config import Settings, get_settings
from tests.test_flow import _setup_profile, _top_founder


# ---------------------------------------------------------------- 1. header injection + URLs
def test_subject_line_breaks_are_stripped_and_send_works(client, auth):
    founder = _top_founder(client, auth)
    e = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).json()
    r = client.put(f"/api/emails/{e['id']}", headers=auth, json={"subject": "Hi\r\nBcc: victim@example.com", "body": e["body"]})
    assert r.status_code == 200 and r.json()["subject"] == "Hi Bcc: victim@example.com"
    client.post(f"/api/emails/{e['id']}/approve", headers=auth)
    r = client.post(f"/api/emails/{e['id']}/send-test", headers=auth)
    assert r.status_code == 200 and r.json()["ok"], r.text


def test_profile_urls_validated(client, auth):
    for bad in ("javascript:alert(1)", "data:text/html,hi", "not a url"):
        r = client.put("/api/profile", headers=auth, json={"name": "T", "linkedin_url": bad})
        assert r.status_code == 422, bad
    r = client.put("/api/profile", headers=auth, json={"name": "T", "github_url": "github.com/someone"})
    assert r.status_code == 200 and r.json()["github_url"] == "https://github.com/someone"


# ---------------------------------------------------------------- 2. rate limits
@pytest.fixture()
def limits_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    rate_limit.reset()
    yield
    rate_limit.reset()


def test_login_brute_force_is_throttled(client, auth, limits_on):
    me = client.get("/api/auth/me", headers=auth).json()["email"]
    codes = [client.post("/api/auth/login", json={"email": me, "password": f"wrong{i}"}).status_code for i in range(12)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
    r = client.post("/api/auth/login", json={"email": me, "password": "wrong"})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0


def test_registration_and_ai_calls_are_throttled(client, auth, limits_on, monkeypatch):
    codes = [client.post("/api/auth/register", json={"email": f"spam{i}@example.org", "password": "spam-pass-1",
                                                     "full_name": "S"}).status_code for i in range(6)]
    assert codes[:5] == [201] * 5 and codes[5] == 429
    monkeypatch.setitem(rate_limit.LIMITS, "ai", (2, 600))
    founder = _top_founder(client, auth)  # resume upload = 1 AI call
    assert client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).status_code == 200
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"], "regenerate": True})
    assert r.status_code == 429


# ---------------------------------------------------------------- 3. secrets + passwords
@pytest.mark.parametrize("pw", ["aaaaaaaa", "password1", "abcdefgh", "12345678"])
def test_weak_passwords_rejected(client, pw):
    r = client.post("/api/auth/register", json={"email": f"w{abs(hash(pw))}@example.org", "password": pw, "full_name": "W"})
    assert r.status_code == 422


def test_production_refuses_default_jwt_secret():
    with pytest.raises(ValidationError):
        Settings(environment="production", jwt_secret="dev-only-change-me")
    with pytest.raises(ValidationError):
        Settings(environment="production", jwt_secret="tooshort-but-8+")
    assert Settings(environment="production", jwt_secret="x" * 40).environment == "production"


# ---------------------------------------------------------------- 4. same-company warning
def test_second_cofounder_requires_confirmation(client, auth):
    _setup_profile(client, auth)
    client.post("/api/matching/recommendations", headers=auth)
    results = client.get("/api/matching/recommendations?limit=200", headers=auth).json()["results"]
    by_co: dict[int, list[int]] = {}
    for m in results:
        by_co.setdefault(m["founder"]["startup"]["id"], []).append(m["founder"]["id"])
    a, b = next(v for v in by_co.values() if len(v) >= 2)[:2]
    assert client.post("/api/emails/generate", headers=auth, json={"founder_id": a}).status_code == 200
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": b})
    assert r.status_code == 428 and "already have an email" in r.json()["detail"]
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": b, "confirm_same_company": True})
    assert r.status_code == 200


# ---------------------------------------------------------------- 5. matches survive a save
def test_profile_save_keeps_matches_and_flags_stale(client, auth):
    prof = _setup_profile(client, auth)
    client.post("/api/matching/recommendations", headers=auth)
    assert client.get("/api/matching/recommendations", headers=auth).json()["stale"] is False
    for k in ("resume_filename", "extraction_method", "updated_at", "completeness", "missing_fields"):
        prof.pop(k, None)
    client.put("/api/profile", headers=auth, json={**prof, "headline": "small edit"})
    r = client.get("/api/matching/recommendations", headers=auth).json()
    assert r["total"] > 0 and r["stale"] is True
    client.post("/api/matching/recommendations", headers=auth)
    assert client.get("/api/matching/recommendations", headers=auth).json()["stale"] is False


# ---------------------------------------------------------------- 7. worked at the founder's company
def test_ex_employee_tie_is_a_commonality(client, auth):
    client.put("/api/profile", headers=auth, json={
        "name": "Priya Nair", "skills": ["Python", "SQL"], "target_roles": ["Product Manager"],
        "preferred_industries": ["Fintech"],
        "experience": [{"company": "Razorpay", "title": "Product Intern", "start": "2025", "end": "2025",
                        "description": "Worked on the payouts dashboard"}]})
    recs = client.post("/api/matching/recommendations", headers=auth).json()["results"]
    rz = [m for m in recs if m["founder"]["startup"]["name"] == "Razorpay"]
    assert rz and all(m["commonalities"] and "worked at Razorpay" in m["commonalities"][0] for m in rz)
    assert all(m["components"]["commonality_bonus"] >= 6 for m in rz)
    e = client.post("/api/emails/generate", headers=auth, json={"founder_id": rz[0]["founder"]["id"]}).json()
    assert "I've already worked at Razorpay" in e["body"], e["body"]


# ---------------------------------------------------------------- re-uploading a different resume
SECOND_RESUME = """Aarav Sharma
Pune, India | github.com/aarav-two

EDUCATION
National Institute of Technology Trichy | M.Tech in Data Science | 2026 - 2028

EXPERIENCE
Data Engineer | Zeta Labs | Jan 2026 - Present
- Built Kafka and Spark pipelines feeding a ClickHouse warehouse.

PROJECTS
StreamGuard - fraud alerts on payment streams
- Real-time anomaly detection on UPI events using Kafka and Python.

SKILLS
Python, Kafka, Spark, ClickHouse, SQL
"""


def test_new_resume_replaces_resume_sections_and_keeps_preferences(client, auth):
    from tests.sample_resume import make_pdf
    prof = _setup_profile(client, auth)  # first resume + target roles / industries / cities
    assert any(p["name"].startswith("AgentDesk") for p in prof["projects"])

    r = client.post("/api/profile/resume", headers=auth,
                    files={"file": ("new.pdf", make_pdf(SECOND_RESUME), "application/pdf")})
    assert r.status_code == 200, r.text
    d = r.json()
    p = d["profile"]
    # resume-derived sections now come from the NEW resume
    assert [e["company"] for e in p["experience"]] == ["Zeta Labs"]
    assert [x["name"] for x in p["projects"]] == ["StreamGuard"]
    assert "Trichy" in p["education"][0]["institution"]
    assert "Kafka" in p["skills"] and "FastAPI" not in p["skills"]
    assert p["resume_filename"] == "new.pdf"
    assert {"experience", "projects", "education", "skills"} <= set(d["replaced_sections"])
    # preferences untouched
    assert p["target_roles"] == prof["target_roles"]
    assert p["preferred_industries"] == prof["preferred_industries"]
    assert p["preferred_locations"] == prof["preferred_locations"]
    # undo snapshot is the old profile and can be restored
    prev = d["previous_profile"]
    assert any(x["name"].startswith("AgentDesk") for x in prev["projects"])
    for k in ("resume_filename", "extraction_method", "updated_at", "completeness", "missing_fields"):
        prev.pop(k, None)
    restored = client.put("/api/profile", headers=auth, json=prev).json()
    assert any(x["name"].startswith("AgentDesk") for x in restored["projects"])


def test_resume_without_a_section_keeps_existing_section(client, auth):
    from tests.sample_resume import make_pdf
    _setup_profile(client, auth)
    no_projects = SECOND_RESUME.split("PROJECTS")[0] + "SKILLS\nPython, Kafka\n"
    d = client.post("/api/profile/resume", headers=auth,
                    files={"file": ("np.pdf", make_pdf(no_projects), "application/pdf")}).json()
    assert any(x["name"].startswith("AgentDesk") for x in d["profile"]["projects"])  # kept, not wiped
    assert "projects" in d["kept_sections"]


# ---------------------------------------------------------------- profile links hidden behind labels/icons
def _linked_resume_pdf() -> bytes:
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 60), "Meera Iyer", fontsize=16)
    page.insert_text((50, 80), "+91 98xxxxxx10 | meera@example.org | GitHub | LinkedIn", fontsize=9)
    gh = page.search_for("GitHub")[0]
    li = page.search_for("LinkedIn")[0]
    page.insert_link({"kind": pymupdf.LINK_URI, "from": gh, "uri": "https://github.com/meera-iyer"})
    page.insert_link({"kind": pymupdf.LINK_URI, "from": li, "uri": "https://in.linkedin.com/in/meera-iyer-07/"})
    body = ("EDUCATION\nIIT Bombay | B.Tech in Computer Science | 2022 - 2026\n\nPROJECTS\n"
            "Ledgerly - expense tracker\n- Built with Python, FastAPI and PostgreSQL. Code\n\nSKILLS\nPython, FastAPI, PostgreSQL\n")
    page.insert_textbox(pymupdf.Rect(50, 100, 560, 700), body, fontsize=9)
    code = page.search_for("Code")[0]  # a project repo link lower down (someone else's org)
    page.insert_link({"kind": pymupdf.LINK_URI, "from": code, "uri": "https://github.com/some-org/ledgerly"})
    data = doc.tobytes()
    doc.close()
    return data


def test_linkedin_and_github_read_from_pdf_hyperlinks(client, auth):
    from app.services.resume_parser import parse_resume
    data = _linked_resume_pdf()
    parsed = parse_resume(data, 5_000_000, use_llm=False)
    assert "linkedin.com" not in parsed.text and "github.com" not in parsed.text  # only labels in the text
    assert parsed.linkedin_url == "https://www.linkedin.com/in/meera-iyer-07"
    assert parsed.github_url == "https://github.com/meera-iyer"  # header link wins over the repo link
    r = client.post("/api/profile/resume", headers=auth, files={"file": ("cv.pdf", data, "application/pdf")})
    p = r.json()["profile"]
    assert p["linkedin_url"] == "https://www.linkedin.com/in/meera-iyer-07"
    assert p["github_url"] == "https://github.com/meera-iyer"


def test_profile_urls_typed_in_text_still_work():
    from app.services.resume_parser import parse_resume
    from tests.sample_resume import make_pdf
    parsed = parse_resume(make_pdf(), 5_000_000, use_llm=False)
    assert parsed.linkedin_url == "https://www.linkedin.com/in/aarav-sample"
    assert parsed.github_url == "https://github.com/aarav-sample"


# ---------------------------------------------------------------- email-finding: evidence, verifier, logout
def test_company_format_evidence_reranks_guesses():
    from app.services.email_discovery import rank_candidates
    ev = {"pattern": "{first}.{last}", "share": 0.71, "agreement": "consensus"}
    top = rank_candidates("Harshil Mathur", "razorpay.com", ev)[0]
    assert top["address"] == "harshil.mathur@razorpay.com" and top["basis"].startswith("company format")
    assert rank_candidates("Harshil Mathur", "razorpay.com", None)[0]["address"] == "harshil@razorpay.com"


def test_discovery_exposes_evidence(client, auth, monkeypatch):
    from app.services import email_discovery
    monkeypatch.setattr(email_discovery, "lookup_mx", lambda d: ("valid", ["aspmx.l.google.com"]))
    founders = client.get("/api/founders", headers=auth).json()
    f = next(x for x in founders if x["startup"]["name"] == "Razorpay")
    d = client.get(f"/api/founders/{f['id']}/email-discovery", headers=auth).json()
    assert d["pattern_evidence"]["agreement"] == "consensus" and d["candidates"][0]["pattern"] == "{first}.{last}"
    assert f["email_status"] == "pattern_evidence" and f["public_email"] is None  # evidence, never an address


class _FakeSMTP:
    """Scripted SMTP server: maps RCPT address -> code."""
    def __init__(self, rcpt_codes, **_):
        self.rcpt_codes = rcpt_codes
    def connect(self, host, port): return (220, b"ok")
    def ehlo(self, name): return (250, b"ok")
    def mail(self, addr): return (250, b"ok")
    def rcpt(self, addr):
        return next(((c, b"x") for k, c in self.rcpt_codes.items() if addr.startswith(k)), (550, b"5.1.1 no such user"))
    def quit(self): return (221, b"bye")


@pytest.mark.parametrize("codes,expected", [
    ({"rp-": 550, "asha@": 250}, "deliverable"),
    ({"rp-": 550, "asha@": 550}, "undeliverable"),
    ({"rp-": 250, "asha@": 250}, "catch_all"),
    ({"rp-": 550, "asha@": 451}, "unknown"),
])
def test_smtp_verifier_outcomes(monkeypatch, codes, expected):
    from app.services import email_verifier
    monkeypatch.setattr(get_settings(), "smtp_verify_enabled", True)
    r = email_verifier.verify("asha@example.com", ["mx.example.com"],
                              smtp_factory=lambda **kw: _FakeSMTP(codes))
    assert r.status == expected


def test_smtp_verifier_disabled_by_default():
    from app.services import email_verifier
    assert email_verifier.verify("a@example.com", ["mx"]).status == "disabled"


def test_logout_revokes_token(client, auth):
    assert client.get("/api/auth/me", headers=auth).status_code == 200
    assert client.post("/api/auth/logout", headers=auth).status_code == 204
    assert client.get("/api/auth/me", headers=auth).status_code == 401


# ---------------------------------------------------------------- matching depth + email quality
def test_alumni_network_tie_is_weaker_than_same_campus():
    from types import SimpleNamespace as N

    from app.services.matching import find_ties
    cand = N(education=[{"institution": "Indian Institute of Technology Madras"}], experience=[])
    other_iit = N(education=["IIT Bombay"], previous_companies=[], startup=N(name="X"), full_name="A B")
    same_iit = N(education=["IIT Madras"], previous_companies=[], startup=N(name="X"), full_name="A B")
    assert find_ties(cand, other_iit) == [("You're both IIT alumni (IIT Madras and IIT Bombay)", 2.0)]
    assert find_ties(cand, same_iit) == [("You both studied at IIT Madras", 6.0)]


def test_non_tech_candidates_get_role_aware_weights(client, auth):
    from app.services.matching import WEIGHTS, WEIGHTS_NON_TECH
    client.put("/api/profile", headers=auth, json={"name": "P", "skills": ["Product Management"],
                                                   "target_roles": ["Product Manager"]})
    assert client.post("/api/matching/recommendations", headers=auth).json()["weights"] == WEIGHTS_NON_TECH
    client.put("/api/profile", headers=auth, json={"name": "P", "skills": ["Python"], "target_roles": ["Backend Engineer"]})
    assert client.post("/api/matching/recommendations", headers=auth).json()["weights"] == WEIGHTS


def test_unverifiable_claims_are_rejected():
    from app.services.email_generator import EmailDraft, FactSheet, validate_draft
    fs = FactSheet(candidate={}, founder={"first_name": "Asha"}, commonalities=[], matched_skills=[], reasons=[],
                   objective="", lines=["Candidate name: Ravi", "Recipient: Asha"])
    d = EmailDraft(subject="Hello", body="Hi Asha, I've been following your work for years. " + "word " * 70)
    assert any("unverifiable" in p for p in validate_draft(d, fs))


def test_templates_vary_across_cofounders(client, auth):
    _setup_profile(client, auth)
    recs = client.post("/api/matching/recommendations", headers=auth).json()["results"]
    bodies = set()
    for m in recs[:8]:
        e = client.post("/api/emails/generate", headers=auth,
                        json={"founder_id": m["founder"]["id"], "confirm_same_company": True}).json()
        bodies.add(e["body"].split("\n\n")[1].split(". ", 1)[1][:40])  # the 'why' sentence opening
        assert " a AI" not in e["body"] and " a ML" not in e["body"]
    assert len(bodies) >= 2


def test_typographic_quotes_and_hyphens_are_not_flagged():
    from app.services.email_generator import EmailDraft, FactSheet, validate_draft
    fs = FactSheet(candidate={}, founder={"first_name": "Asha"}, commonalities=[], matched_skills=[], reasons=[],
                   objective="", lines=["Candidate name: Ravi", "Recipient: Asha"])
    d = EmailDraft(subject="Hello", body="Hi Asha, I’m Ravi. " + "word " * 70 + "Could we do a 15‑minute call?")
    assert validate_draft(d, fs) == []


def test_hometown_and_activity_ties():
    from types import SimpleNamespace as N

    from app.services.matching import find_ties
    f = N(education=[], previous_companies=[], startup=N(name="Juspay"), full_name="Vimal Kumar",
          hometown="Tiruchirappalli (Trichy), Tamil Nadu", activities=["Physics Olympiad"])
    cand = N(education=[], experience=[], hometown="Trichy", activities=["Indian Physics Olympiad (INPhO) 2019"])
    ties = [t for t, _ in find_ties(cand, f)]
    assert "You're both from Tiruchirappalli (Trichy)" in ties
    assert "You both have Physics Olympiad in your background" in ties
    other = N(education=[], experience=[], hometown="Chennai", activities=["Math Olympiad"])
    assert find_ties(other, f) == []  # different city, different olympiad: no false tie


def test_repair_deletes_only_the_unsupported_sentence():
    from app.services.email_generator import EmailDraft, FactSheet, repair_by_deletion, validate_draft
    fs = FactSheet(candidate={"target_role": "Backend Engineer"}, founder={"first_name": "Asha", "company": "Acme"},
                   commonalities=[], matched_skills=[], reasons=[], objective="",
                   lines=["Candidate name: Ravi", "Recipient: Asha, CEO of Acme", "Candidate project: Ledger"])
    good = "I built Ledger, a small double entry tool, and I enjoy backend work. " * 6
    d = EmailDraft(subject="Backend role at Acme",
                   body=f"Hi Asha,\n\nI have been following Acme for years. {good}\n\nThanks,\nRavi")
    problems = validate_draft(d, fs)
    assert problems and "unverifiable" in problems[0]
    fixed, n = repair_by_deletion(d, fs, problems)
    assert n == 1 and "following" not in fixed.body and "Ledger" in fixed.body and validate_draft(fixed, fs) == []
    # an invented fact spread across many sentences is not "repaired": caller falls back to the template
    spread = EmailDraft(subject="Hello there", body="Hi Asha,\n\n" + "We met at Davos. " * 5 + good)
    assert repair_by_deletion(spread, fs, validate_draft(spread, fs)) is None


# ---------------------------------------------------------------- matching v2
def test_results_are_company_diverse_and_pick_the_right_contact(client, auth):
    client.put("/api/profile", headers=auth, json={
        "name": "Asha", "skills": ["Python", "PyTorch", "LLMs", "Kubernetes", "MLOps"],
        "target_roles": ["AI/ML Engineer"], "preferred_industries": ["AI / ML"]})
    res = client.post("/api/matching/recommendations", headers=auth).json()["results"]
    top10 = res[:10]
    assert len({m["founder"]["startup"]["id"] for m in top10}) == 10  # no co-founder clustering
    tf = next(m for m in res if m["founder"]["startup"]["name"] == "TrueFoundry")  # first TrueFoundry entry
    assert "CTO" in tf["founder"]["designation"]  # engineer -> technical co-founder first


def test_rare_and_related_skills_count_more():
    from types import SimpleNamespace as N

    from app.services.matching import RELATED_SKILLS, skill_idf
    st = lambda i, tech: N(id=i, technologies=tech, tags=[], description="", )  # noqa: E731
    founders = [N(startup_id=i, startup=st(i, t), expertise=[], background="")
                for i, t in enumerate([["Python", "ClickHouse"], ["Python"], ["Python"], ["Python", "Go"]])]
    idf = skill_idf(founders)
    assert idf["ClickHouse"] > idf["Python"]
    assert "Next.js" in RELATED_SKILLS["React"]
