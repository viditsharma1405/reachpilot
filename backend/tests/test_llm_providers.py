"""Provider chain: Gemini -> Groq -> (Ollama), with HTTP mocked (no keys, no network)."""
import json
import logging

import httpx
import pytest

from app.core.config import get_settings
from app.services import llm

FAKE_GEMINI_KEY = "test-gemini-key-not-real"
FAKE_GROQ_KEY = "test-groq-key-not-real"


@pytest.fixture()
def chain(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_enabled", True)
    monkeypatch.setattr(s, "llm_providers", "gemini,groq")
    monkeypatch.setattr(s, "gemini_api_key", FAKE_GEMINI_KEY)
    monkeypatch.setattr(s, "groq_api_key", FAKE_GROQ_KEY)
    llm._cooldown_until.clear()
    calls: list[str] = []
    yield s, calls
    llm._cooldown_until.clear()


def _gemini_ok(payload: dict) -> httpx.Response:
    body = {"candidates": [{"content": {"parts": [{"text": "thinking...", "thought": True}, {"text": json.dumps(payload)}]}}]}
    return httpx.Response(200, json=body)


def _groq_ok(payload: dict) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})


def _router(calls, gemini, groq):
    def post(url, **kw):
        if "generativelanguage" in url:
            calls.append("gemini")
            assert kw["headers"]["x-goog-api-key"] == FAKE_GEMINI_KEY
            assert kw["json"]["generationConfig"]["responseMimeType"] == "application/json"
            return gemini()
        if "api.groq.com" in url:
            calls.append("groq")
            assert kw["headers"]["Authorization"] == f"Bearer {FAKE_GROQ_KEY}"
            assert kw["json"]["response_format"] == {"type": "json_object"}
            return groq()
        raise AssertionError(url)
    return post


def test_gemini_is_primary(chain, monkeypatch):
    s, calls = chain
    monkeypatch.setattr(llm.httpx, "post", _router(calls, lambda: _gemini_ok({"a": 1}), lambda: _groq_ok({"a": 2})))
    assert llm.generate_json("p", "s") == {"a": 1}
    assert calls == ["gemini"] and llm.last_label() == f"gemini:{s.gemini_model}"


def test_groq_fallback_on_rate_limit_and_cooldown(chain, monkeypatch, caplog):
    s, calls = chain
    monkeypatch.setattr(llm.httpx, "post", _router(calls, lambda: httpx.Response(429, json={"error": "quota"}),
                                                   lambda: _groq_ok({"b": 1})))
    with caplog.at_level(logging.WARNING):
        assert llm.generate_json("p", "s") == {"b": 1}
        assert llm.last_label() == f"groq:{s.groq_model}"
        # Gemini is cooling down: the next call goes straight to Groq.
        assert llm.generate_json("p", "s") == {"b": 1}
    assert calls == ["gemini", "groq", "groq"]
    assert FAKE_GEMINI_KEY not in caplog.text and FAKE_GROQ_KEY not in caplog.text  # keys never logged


def test_fallback_on_network_error_and_malformed_json(chain, monkeypatch):
    _, calls = chain

    def gemini():
        raise httpx.ConnectTimeout("timeout")
    monkeypatch.setattr(llm.httpx, "post", _router(calls, gemini, lambda: httpx.Response(
        200, json={"choices": [{"message": {"content": "Sure! ```json\n{\"c\": 3}\n```"}}]})))
    assert llm.generate_json("p", "s") == {"c": 3}  # salvaged from prose / code fence


def test_all_bad_json_raises_bad_output(chain, monkeypatch):
    _, calls = chain
    bad = lambda: httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "not json"}]}}]})  # noqa: E731
    monkeypatch.setattr(llm.httpx, "post", _router(calls, bad, lambda: httpx.Response(
        200, json={"choices": [{"message": {"content": "nope"}}]})))
    with pytest.raises(llm.LLMBadOutput):
        llm.generate_json("p", "s")


def test_all_providers_down_raises_unavailable(chain, monkeypatch):
    _, calls = chain
    monkeypatch.setattr(llm.httpx, "post", _router(calls, lambda: httpx.Response(500), lambda: httpx.Response(503)))
    with pytest.raises(llm.LLMUnavailable) as exc:
        llm.generate_json("p", "s")
    assert not isinstance(exc.value, llm.LLMBadOutput)


def test_no_keys_means_no_cloud_providers(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_enabled", True)
    monkeypatch.setattr(s, "llm_providers", "gemini,groq")
    monkeypatch.setattr(s, "gemini_api_key", "")
    monkeypatch.setattr(s, "groq_api_key", "")
    assert llm.active_providers() == [] and not llm.is_available()
    with pytest.raises(llm.LLMUnavailable):
        llm.generate_json("p", "s")


def test_email_generation_records_provider(chain, client, auth, monkeypatch):
    """End to end: a grounded Gemini draft is accepted and labelled with the provider."""
    s, calls = chain
    from tests.test_flow import _top_founder
    monkeypatch.setattr(s, "llm_providers", "")  # profile setup must not touch any provider
    founder = _top_founder(client, auth)
    monkeypatch.setattr(s, "llm_providers", "gemini,groq")
    first = founder["full_name"].split()[0]
    company = founder["startup"]["name"]
    body = (f"Hi {first},\n\nI'm Aarav Sharma, a computer science student at IIT Madras. I recently built AgentDesk, "
            f"a multi-agent system using RAG and embeddings, and the work {company} does in this space is close to what "
            "I enjoy building most. I work with Python, FastAPI and PostgreSQL day to day, and I would like to learn how "
            "your team approaches these problems in production. Would you be open to a short call next week, or could "
            "you point me to the right person on the team? I would be grateful for either.\n\nThanks,\nAarav")
    monkeypatch.setattr(llm.httpx, "post", _router(calls, lambda: _gemini_ok({"subject": f"Engineering at {company}", "body": body}),
                                                   lambda: _groq_ok({})))
    r = client.post("/api/emails/generate", headers=auth, json={"founder_id": founder["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["generation_method"] == f"llm:gemini:{s.gemini_model}", r.json()["generation_warnings"]


def test_groq_json_failure_is_bad_output_not_outage(chain, monkeypatch):
    s, calls = chain
    monkeypatch.setattr(s, "llm_providers", "groq")
    monkeypatch.setattr(llm.httpx, "post", _router(calls, lambda: httpx.Response(500), lambda: httpx.Response(
        400, json={"error": {"message": "Failed to generate JSON.", "code": "json_validate_failed"}})))
    with pytest.raises(llm.LLMBadOutput):
        llm.generate_json("p", "s")
    assert "groq" not in llm._cooldown_until  # still usable for the retry


def test_rate_limit_honours_retry_after(chain, monkeypatch):
    s, calls = chain
    monkeypatch.setattr(s, "llm_providers", "groq")
    monkeypatch.setattr(llm.httpx, "post", _router(calls, lambda: httpx.Response(500), lambda: httpx.Response(
        429, headers={"retry-after": "7"}, json={"error": "rate"})))
    with pytest.raises(llm.LLMUnavailable):
        llm.generate_json("p", "s")
    import time as _t
    assert 5 < llm._cooldown_until["groq"] - _t.monotonic() <= 7


def test_duration_numbers_are_not_flagged():
    from app.services.email_generator import EmailDraft, FactSheet, validate_draft
    fs = FactSheet(candidate={}, founder={"first_name": "Asha"}, commonalities=[], matched_skills=[], reasons=[],
                   objective="", lines=["Candidate name: Ravi", "Recipient: Asha"])
    ok = EmailDraft(subject="Hello", body="Hi Asha, " + "word " * 70 + "Would a 15-minute chat work? Or 20 minutes?")
    assert validate_draft(ok, fs) == []
    bad = EmailDraft(subject="Hello", body="Hi Asha, " + "word " * 70 + "I grew revenue 300% last year.")
    assert any("300" in p for p in validate_draft(bad, fs))
