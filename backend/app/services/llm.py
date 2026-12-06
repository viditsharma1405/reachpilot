"""Thin client for a local Ollama server (open-source models, no API key).

Every caller must handle `LLMUnavailable` and fall back to deterministic logic, so
the product keeps working on hosts where no model can run.
"""
import json
import logging
import time

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    pass


_status_cache: dict[str, tuple[float, bool]] = {}
_STATUS_TTL = 30.0


def is_available(model: str | None = None) -> bool:
    s = get_settings()
    if not s.llm_enabled:
        return False
    model = model or s.ollama_model
    cached = _status_cache.get(model)
    if cached and time.monotonic() - cached[0] < _STATUS_TTL:
        return cached[1]
    ok = False
    try:
        r = httpx.get(f"{s.ollama_base_url}/api/tags", timeout=2.0)
        if r.status_code == 200:
            names = {m.get("name", "").split(":")[0] for m in r.json().get("models", [])}
            ok = model.split(":")[0] in names
    except httpx.HTTPError:
        ok = False
    _status_cache[model] = (time.monotonic(), ok)
    return ok


def generate_json(prompt: str, system: str, temperature: float = 0.4) -> dict:
    """Ask the model for a JSON object. Raises LLMUnavailable on any transport/parse failure."""
    s = get_settings()
    if not is_available():
        raise LLMUnavailable("Local model not reachable")
    try:
        r = httpx.post(
            f"{s.ollama_base_url}/api/generate",
            json={
                "model": s.ollama_model,
                "system": system,
                "prompt": prompt,
                "format": "json",
                "stream": False,
                "options": {"temperature": temperature, "num_ctx": 4096},
            },
            timeout=s.llm_timeout_seconds,
        )
        r.raise_for_status()
        return json.loads(r.json()["response"])
    except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
        log.warning("LLM call failed: %s", exc)
        _status_cache.pop(s.ollama_model, None)
        raise LLMUnavailable(str(exc)) from exc


def embed(texts: list[str]) -> list[list[float]]:
    s = get_settings()
    if not is_available(s.ollama_embed_model):
        raise LLMUnavailable("Embedding model not reachable")
    try:
        r = httpx.post(
            f"{s.ollama_base_url}/api/embed",
            json={"model": s.ollama_embed_model, "input": texts},
            timeout=s.llm_timeout_seconds,
        )
        r.raise_for_status()
        return r.json()["embeddings"]
    except (httpx.HTTPError, KeyError) as exc:
        log.warning("Embedding call failed: %s", exc)
        _status_cache.pop(s.ollama_embed_model, None)
        raise LLMUnavailable(str(exc)) from exc
