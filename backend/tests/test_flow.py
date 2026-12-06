"""End-to-end API flow + edge cases from the assignment checklist."""
from app.services import llm
from tests.sample_resume import make_pdf


def _upload(client, auth, data=None, name="resume.pdf"):
    return client.post("/api/profile/resume", headers=auth,
                       files={"file": (name, data if data is not None else make_pdf(), "application/pdf")})


def _setup_profile(client, auth):
    r = _upload(client, auth)
    assert r.status_code == 200, r.text
    prof = r.json()["profile"]
    prof.update(target_roles=["AI/ML Engineer", "Backend Engineer"],
                preferred_industries=["AI / ML", "Developer Tools"], preferred_locations=["Bengaluru"])
    for k in ("resume_filename", "extraction_method", "updated_at", "completeness", "missing_fields"):
        prof.pop(k, None)
    r = client.put("/api/profile", headers=auth, json=prof)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- auth
def test_unauthorized_requests_rejected(client):
    for path in ("/api/profile", "/api/startups", "/api/matching/recommendations", "/api/outreach", "/api/dashboard/stats"):
        assert client.get(path).status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_register_login_and_duplicate(client):
    body = {"email": "dup@example.org", "password": "supersecret1", "full_name": "Dup"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409
    assert client.post("/api/auth/login", json={"email": "dup@example.org", "password": "wrong-pass"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "DUP@example.org", "password": "supersecret1"})
    assert r.status_code == 200 and r.json()["access_token"]


def test_register_validation(client):
    r = client.post("/api/auth/register", json={"email": "not-an-email", "password": "x", "full_name": ""})
    assert r.status_code == 422


# ---------------------------------------------------------------- resume
def test_resume_extraction(client, auth):
    r = _upload(client, auth)
    assert r.status_code == 200, r.text
    data = r.json()
    p = data["profile"]
    assert data["extraction_method"] == "heuristic"
    assert p["education"] and "Madras" in p["education"][0]["institution"]
    assert any(e["company"] == "Acme Analytics" for e in p["experience"])
    for skill in ("Python", "FastAPI", "PostgreSQL", "Docker", "React"):
        assert skill in p["skills"]
    assert any(pr["name"].startswith("AgentDesk") for pr in p["projects"])
    # Nothing invented: every skill must be traceable to the resume text
    assert "Kotlin" not in p["skills"] and "Java" not in p["skills"]


def test_invalid_uploads(client, auth):
    assert _upload(client, auth, b"hello world", "resume.pdf").status_code == 422          # not a PDF
    assert _upload(client, auth, make_pdf(), "resume.docx").status_code == 415             # wrong type
    assert _upload(client, auth, b"", "resume.pdf").status_code == 422                     # empty
    assert _upload(client, auth, b"%PDF-1.4 corrupted", "resume.pdf").status_code == 422  # corrupted
    r = _upload(client, auth, make_pdf("Hi"), "resume.pdf")                                # no text layer
    assert r.status_code == 422 and "readable text" in r.json()["detail"]


# ---------------------------------------------------------------- data
def test_startup_directory(client, auth):
    r = client.get("/api/startups", headers=auth)
    assert r.status_code == 200 and len(r.json()) >= 30
    s = r.json()[0]
    assert s["source_urls"] and s["founders"]
    assert client.get("/api/startups?industry=Fintech", headers=auth).json()
    assert client.get("/api/startups/99999", headers=auth).status_code == 404
    facets = client.get("/api/startups/facets", headers=auth).json()
    assert "AI / ML" in facets["industries"] and "Bengaluru" in facets["locations"]


def test_no_fabricated_emails(client, auth):
    founders = client.get("/api/founders", headers=auth).json()
    assert len(founders) >= 60
    for f in founders:
        assert f["public_email"] is None or f["email_status"] == "public_listed"


# ---------------------------------------------------------------- matching
def test_empty_profile_cannot_match(client, auth):
    r = client.put("/api/profile", headers=auth, json={"name": "Empty"})
    assert r.status_code == 200
    r = client.post("/api/matching/recommendations", headers=auth)
    assert r.status_code == 400 and "empty" in r.json()["detail"].lower()


def test_recommendations_ranked_and_explained(client, auth):
    _setup_profile(client, auth)
    r = client.post("/api/matching/recommendations", headers=auth)
    assert r.status_code == 200, r.text
    data = r.json()
    results = data["results"]
    assert data["total"] >= 60 and data["semantic_method"] == "tfidf"
    # Company-diverse order: one founder per startup first (sorted by score), then co-founders.
    first_seen, primary = set(), []
    for m in results:
        sid = m["founder"]["startup"]["id"]
        if sid in first_seen:
            break
        first_seen.add(sid)
        primary.append(m["score"])
    assert primary == sorted(primary, reverse=True) and len(primary) == len({m["founder"]["startup"]["id"] for m in results})
    top = results[0]
    assert top["reasons"] and 0 <= top["score"] <= 100
    c = top["components"]
    w = data["weights"]
    expected = w["skill"] * c["skill"] + w["industry"] * c["industry"] + w["role"] * c["role"] + w["experience"] * c["experience"] + c["commonality_bonus"]
    assert abs(min(100, expected) - top["score"]) < 0.2  # score is exactly the documented formula
    # An AI/dev-tools candidate in Bengaluru should rank such startups above, e.g., EdTech
    top_inds = [m["founder"]["startup"]["industry"] for m in results[:8]]
    assert sum(i in ("AI / ML", "Developer Tools") for i in top_inds) >= 5
    # IIT Madras candidate shares a school with IIT Madras founders -> commonality surfaced
    iitm = [m for m in results if any("IIT Madras" in c for c in m["commonalities"])]
    assert iitm and all(m["components"]["commonality_bonus"] > 0 for m in iitm)
    # filters
    f = client.get("/api/matching/recommendations?industry=Fintech&min_score=10", headers=auth).json()
    assert all(m["founder"]["startup"]["industry"] == "Fintech" and m["score"] >= 10 for m in f["results"])


def test_founder_profile_and_email_discovery(client, auth, monkeypatch):
    _setup_profile(client, auth)
    client.post("/api/matching/recommendations", headers=auth)
    fid = client.get("/api/founders", headers=auth).json()[0]["id"]
    r = client.get(f"/api/founders/{fid}", headers=auth)
    assert r.status_code == 200 and r.json()["match"]["reasons"]
    assert client.get("/api/founders/999999", headers=auth).status_code == 404

    from app.services import email_discovery
    monkeypatch.setattr(email_discovery, "lookup_mx", lambda d: ("valid", ["aspmx.l.google.com"]))
    d = client.get(f"/api/founders/{fid}/email-discovery", headers=auth).json()
    assert d["candidates"] and d["smtp_verification"] == "disabled"
    assert all(c["address"].endswith("@" + d["domain"]) for c in d["candidates"])


# ---------------------------------------------------------------- emails + outreach
def _top_founder(client, auth):
    _setup_profile(client, auth)
    client.post("/api/matching/recommendations", headers=auth)
    return client.get("/api/matching/recommendations", headers=auth).json()["results"][0]["founder"]


def test_full_email_lifecycle(client, auth):
    founder = _top_founder(client, auth)
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]})
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["status"] == "draft" and e["generation_method"] == "template"
    first = founder["full_name"].split()[0]
    assert e["body"].startswith(f"Hi {first},")
    assert 60 <= e["word_count"] <= 170, e["body"]
    assert e["personalization"] and e["facts_used"]

    # duplicate outreach prevented
    assert client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).status_code == 409

    # cannot send before approval
    assert client.post(f"/api/emails/{e['id']}/send-test", headers=auth).status_code == 409

    # edit -> approve -> edit again resets approval -> re-approve
    r = client.put(f"/api/emails/{e['id']}", headers=auth, json={"subject": "Hello there", "body": e["body"] + "\nP.S. thanks"})
    assert r.status_code == 200 and r.json()["subject"] == "Hello there"
    assert client.post(f"/api/emails/{e['id']}/approve", headers=auth).json()["status"] == "approved"
    r = client.put(f"/api/emails/{e['id']}", headers=auth, json={"subject": "Hello again", "body": e["body"]})
    assert r.json()["status"] == "draft"
    assert client.post(f"/api/emails/{e['id']}/approve", headers=auth).json()["status"] == "approved"

    # send (file backend) -> only to the test recipient
    r = client.post(f"/api/emails/{e['id']}/send-test", headers=auth)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["ok"] and out["outreach"]["status"] == "sent_test"
    assert out["outreach"]["sent_to"].endswith("@example.org")
    assert founder["full_name"] not in (out["outreach"]["sent_to"] or "")

    # tracking: manual status updates with transitions enforced
    assert client.put(f"/api/outreach/{e['id']}/status", headers=auth, json={"status": "draft"}).status_code == 409
    r = client.put(f"/api/outreach/{e['id']}/status", headers=auth, json={"status": "replied", "note": "Founder replied!"})
    assert r.status_code == 200 and r.json()["status"] == "replied"
    events = [ev["event_type"] for ev in r.json()["events"]]
    assert events[0] == "generated" and "sent_test" in events and events[-1] == "status_changed"

    # sent emails cannot be edited or deleted
    assert client.put(f"/api/emails/{e['id']}", headers=auth, json={"subject": "x", "body": "y"}).status_code == 409
    assert client.delete(f"/api/outreach/{e['id']}", headers=auth).status_code == 409

    stats = client.get("/api/dashboard/stats", headers=auth).json()
    assert stats["emails_generated"] == 1 and stats["replied"] == 1 and stats["sent_test"] == 1 and stats["total_startups"] >= 30


def test_other_users_cannot_access_email(client, auth):
    founder = _top_founder(client, auth)
    e = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).json()
    other = client.post("/api/auth/register", json={"email": "intruder@example.org", "password": "supersecret1", "full_name": "X"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/api/emails/{e['id']}", headers=h2).status_code == 404


def test_smtp_failure_recorded(client, auth, monkeypatch):
    founder = _top_founder(client, auth)
    e = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).json()
    client.post(f"/api/emails/{e['id']}/approve", headers=auth)
    from app.services import email_sender

    def boom(msg, settings):
        raise email_sender.SendFailed("SMTP error: connection refused")
    monkeypatch.setattr(email_sender, "deliver", boom)
    r = client.post(f"/api/emails/{e['id']}/send-test", headers=auth)
    assert r.status_code == 200 and r.json()["ok"] is False
    o = r.json()["outreach"]
    assert o["status"] == "approved" and "connection refused" in o["error_detail"] and o["send_attempts"] == 1


def test_send_blocked_without_recipient_or_to_founder_domain(client, auth, monkeypatch):
    founder = _top_founder(client, auth)
    e = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).json()
    client.post(f"/api/emails/{e['id']}/approve", headers=auth)
    from app.core.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "test_recipient", "")
    r = client.post(f"/api/emails/{e['id']}/send-test", headers=auth)
    assert r.status_code == 412 and "TEST_RECIPIENT" in r.json()["detail"]
    monkeypatch.setattr(s, "test_recipient", "someone@razorpay.com")  # a startup domain in our DB
    r = client.post(f"/api/emails/{e['id']}/send-test", headers=auth)
    assert r.status_code == 412 and "startup's domain" in r.json()["detail"]
    monkeypatch.setattr(s, "test_recipient", "not-an-email")
    assert client.post(f"/api/emails/{e['id']}/send-test", headers=auth).status_code == 412


def test_hallucinating_model_falls_back_to_template(client, auth, monkeypatch):
    """If the model invents facts, the validator rejects it and we use the fact-only template."""
    founder = _top_founder(client, auth)
    first = founder["full_name"].split()[0]
    fake = {"subject": "Loved meeting you at Davos", "personalization": [],
            "body": f"Hi {first},\n\nGreat meeting you at Davos last year with our mutual friend Priyanka. "
                    "I won the Google Code Jam in 2023 and grew revenue by 300% at Stripe. " * 3 + "\nThanks"}
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: fake)
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]})
    assert r.status_code == 200
    e = r.json()
    assert e["generation_method"] == "template"
    assert "Davos" not in e["body"] and "Stripe" not in e["body"]
    assert any("fact check" in w for w in e["generation_warnings"])


def test_model_unavailable_still_generates(client, auth, monkeypatch):
    founder = _top_founder(client, auth)

    def down(*a, **k):
        raise llm.LLMUnavailable("connection refused")
    monkeypatch.setattr(llm, "generate_json", down)
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]})
    assert r.status_code == 200 and r.json()["generation_method"] == "template"
    assert any("available" in w for w in r.json()["generation_warnings"])


def test_regenerate_replaces_draft(client, auth):
    founder = _top_founder(client, auth)
    e = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]}).json()
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"], "regenerate": True, "tone": "formal"})
    assert r.status_code == 200 and r.json()["id"] == e["id"] and r.json()["body"].startswith("Dear")


def test_database_down_returns_503(client, auth, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.services import profile_service

    def broken(*a, **k):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
    monkeypatch.setattr(profile_service, "get_or_create", broken)
    r = client.get("/api/profile", headers=auth)
    assert r.status_code == 503 and "Database" in r.json()["detail"]


def test_malformed_model_json_is_retried_then_falls_back(client, auth, monkeypatch):
    founder = _top_founder(client, auth)
    calls = {"n": 0}

    def bad(*a, **k):
        calls["n"] += 1
        raise llm.LLMBadOutput("Model returned malformed JSON")
    monkeypatch.setattr(llm, "generate_json", bad)
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]})
    assert r.status_code == 200 and calls["n"] == 2
    assert any("fact check" in w for w in r.json()["generation_warnings"])
