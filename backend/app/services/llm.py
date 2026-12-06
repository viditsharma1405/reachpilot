"""LLM client with a provider chain: Gemini -> Groq -> Ollama (local) by default.

* Order comes from `LLM_PROVIDERS` (e.g. "gemini,groq,ollama"). A cloud provider only
  takes part when its API key is set in the server environment; keys never leave
  the backend and are never logged.
* If a provider errors (rate limit, 5xx, timeout, bad key) it is skipped for a short
  cool-down and the next one is tried. If it answers with malformed JSON, the next
  provider is tried too.
* If every provider fails, callers get `LLMUnavailable` (or `LLMBadOutput`) and fall
  back to deterministic logic, so the product works with no keys and no model at all.
"""
import contextvars
import json
import logging
import time

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
COOLDOWN_SECONDS = 60.0


class LLMUnavailable(RuntimeError):
    pass


class LLMBadOutput(LLMUnavailable):
    """A model answered, but not with valid JSON. Callers may retry."""


class _ProviderError(RuntimeError):
    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


_last_label: contextvars.ContextVar[str | None] = contextvars.ContextVar("llm_last_label", default=None)
_cooldown_until: dict[str, float] = {}
_ollama_cache: dict[str, tuple[float, bool]] = {}
_OLLAMA_TTL = 30.0


# ------------------------------------------------------------------ provider plumbing
def _ollama_has(model: str) -> bool:
    s = get_settings()
    cached = _ollama_cache.get(model)
    if cached and time.monotonic() - cached[0] < _OLLAMA_TTL:
        return cached[1]
    ok = False
    try:
        r = httpx.get(f"{s.ollama_base_url}/api/tags", timeout=2.0)
        if r.status_code == 200:
            names = {m.get("name", "").split(":")[0] for m in r.json().get("models", [])}
            ok = model.split(":")[0] in names
    except httpx.HTTPError:
        ok = False
    _ollama_cache[model] = (time.monotonic(), ok)
    return ok


def _model_for(name: str) -> str:
    s = get_settings()
    return {"gemini": s.gemini_model, "groq": s.groq_model, "ollama": s.ollama_model}.get(name, "?")


def _configured(name: str) -> bool:
    s = get_settings()
    if name == "gemini":
        return bool(s.gemini_api_key)
    if name == "groq":
        return bool(s.groq_api_key)
    if name == "ollama":
        return _ollama_has(s.ollama_model)
    return False


def provider_order() -> list[str]:
    s = get_settings()
    if not s.llm_enabled:
        return []
    return [p.strip().lower() for p in s.llm_providers.split(",") if p.strip()]


def active_providers() -> list[str]:
    """Providers that are configured right now (keys present / local model reachable)."""
    return [p for p in provider_order() if _configured(p)]


def describe_chain() -> str:
    """Human-readable chain for the status endpoint, e.g. 'gemini:gemini-3.5-flash-lite → groq:openai/gpt-oss-120b'."""
    return " → ".join(f"{p}:{_model_for(p)}" for p in active_providers())


def _raise_for_status(r: httpx.Response, name: str) -> None:
    if r.status_code < 400:
        return
    body = r.text[:200]
    # Groq JSON mode: the model produced invalid JSON. That's bad output, not an outage.
    if r.status_code == 400 and ("json_validate_failed" in r.text or "Failed to generate JSON" in r.text):
        raise LLMBadOutput(f"{name} could not produce valid JSON")
    retry_after = None
    if r.status_code == 429:
        try:
            retry_after = float(r.headers.get("retry-after", ""))
        except ValueError:
            retry_after = None
    # Never include request headers (they carry the key); keep body short.
    raise _ProviderError(f"{name} HTTP {r.status_code}: {body}", retry_after)


def _call_gemini(prompt: str, system: str, temperature: float) -> str:
    s = get_settings()
    r = httpx.post(
        GEMINI_URL.format(model=s.gemini_model),
        headers={"x-goog-api-key": s.gemini_api_key, "Content-Type": "application/json"},
        json={
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
        },
        timeout=s.llm_timeout_seconds,
    )
    _raise_for_status(r, "gemini")
    data = r.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError) as exc:
        reason = (data.get("promptFeedback") or {}).get("blockReason") or "no candidates"
        raise _ProviderError(f"gemini returned no text ({reason})") from exc
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def _call_groq(prompt: str, system: str, temperature: float) -> str:
    s = get_settings()
    body = {
        "model": s.groq_model,
        "messages": [
            {"role": "system", "content": system + " Respond with a single JSON object."},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "response_format": {"type": "json_object"},
    }
    if s.groq_model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"  # reasoning models: keep latency and tokens down
    r = httpx.post(GROQ_URL, headers={"Authorization": f"Bearer {s.groq_api_key}"}, json=body,
                   timeout=s.llm_timeout_seconds)
    _raise_for_status(r, "groq")
    try:
        return r.json()["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError) as exc:
        raise _ProviderError("groq returned no message") from exc


def _call_ollama(prompt: str, system: str, temperature: float) -> str:
    s = get_settings()
    r = httpx.post(
        f"{s.ollama_base_url}/api/generate",
        json={"model": s.ollama_model, "system": system, "prompt": prompt, "format": "json", "stream": False,
              "options": {"temperature": temperature, "num_ctx": 4096}},
        timeout=s.llm_timeout_seconds,
    )
    _raise_for_status(r, "ollama")
    return r.json().get("response", "")


_CALLERS = {"gemini": _call_gemini, "groq": _call_groq, "ollama": _call_ollama}


def _parse_json(raw: str) -> dict:
    try:
        out = json.loads(raw)
    except json.JSONDecodeError:
        # Models sometimes wrap JSON in prose or code fences; salvage the outermost object.
        start, end = raw.find("{"), raw.rfind("}")
        if start == -1 or end <= start:
            raise LLMBadOutput("Model returned malformed JSON") from None
        try:
            out = json.loads(raw[start:end + 1])
        except json.JSONDecodeError:
            raise LLMBadOutput("Model returned malformed JSON") from None
    if not isinstance(out, dict):
        raise LLMBadOutput("Model returned JSON that is not an object")
    return out


# ------------------------------------------------------------------ public API
def is_available(model: str | None = None) -> bool:
    """With `model`: is that local Ollama model reachable (used for embeddings).
    Without: is at least one generation provider usable right now."""
    if model is not None:
        return get_settings().llm_enabled and _ollama_has(model)
    return bool(active_providers())


def last_label() -> str | None:
    """`provider:model` that served the most recent successful call in this context."""
    return _last_label.get()


def generate_json(prompt: str, system: str, temperature: float = 0.4) -> dict:
    """Ask the provider chain for a JSON object.

    Raises LLMBadOutput if a provider answered but none produced valid JSON,
    or LLMUnavailable if no provider could be reached at all."""
    chain = active_providers()
    if not chain:
        raise LLMUnavailable("No LLM provider configured or reachable")
    saw_bad_output = False
    now = time.monotonic()
    for name in chain:
        if _cooldown_until.get(name, 0) > now:
            continue
        try:
            raw = _CALLERS[name](prompt, system, temperature)
            result = _parse_json(raw)
        except LLMBadOutput:
            log.info("LLM %s returned malformed JSON; trying next provider", name)
            saw_bad_output = True
            continue
        except (_ProviderError, httpx.HTTPError, ValueError) as exc:
            wait = COOLDOWN_SECONDS
            if isinstance(exc, _ProviderError) and exc.retry_after is not None:
                wait = max(1.0, min(COOLDOWN_SECONDS, exc.retry_after))  # honour the provider's Retry-After
            log.warning("LLM provider %s failed (%s); cooling down %ss", name, str(exc)[:160], int(wait))
            _cooldown_until[name] = time.monotonic() + wait
            if name == "ollama":
                _ollama_cache.pop(get_settings().ollama_model, None)
            continue
        _last_label.set(f"{name}:{_model_for(name)}")
        return result
    if saw_bad_output:
        raise LLMBadOutput("Model returned malformed JSON")
    raise LLMUnavailable("All LLM providers failed or are cooling down")


def embed(texts: list[str]) -> list[list[float]]:
    """Local embeddings via Ollama (nomic-embed-text). Callers fall back to TF-IDF."""
    s = get_settings()
    if not is_available(s.ollama_embed_model):
        raise LLMUnavailable("Embedding model not reachable")
    try:
        r = httpx.post(f"{s.ollama_base_url}/api/embed", json={"model": s.ollama_embed_model, "input": texts},
                       timeout=s.llm_timeout_seconds)
        r.raise_for_status()
        return r.json()["embeddings"]
    except (httpx.HTTPError, KeyError) as exc:
        log.warning("Embedding call failed: %s", exc)
        _ollama_cache.pop(s.ollama_embed_model, None)
        raise LLMUnavailable(str(exc)) from exc
