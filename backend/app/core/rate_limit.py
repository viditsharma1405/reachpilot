"""Small in-process sliding-window rate limiter.

Good enough for a single-instance deployment (Render free tier runs one process).
With several instances, swap the store for Redis (same interface).

Limits are deliberately generous for real use and tight for abuse:
  login         10 attempts / 5 min per IP+email   (brute force)
  register       5 accounts / hour per IP          (account spam)
  ai             20 LLM calls / 10 min per user     (quota exhaustion: generate, regenerate, resume upload)
  send_test      10 sends / hour per user           (inbox flooding)
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import get_settings

LIMITS: dict[str, tuple[int, int]] = {
    "login": (10, 300),
    "register": (5, 3600),
    "ai": (20, 600),
    "send_test": (10, 3600),
}

_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def client_ip(request: Request) -> str:
    # Uvicorn resolves X-Forwarded-For into request.client when started with
    # --proxy-headers and trusted --forwarded-allow-ips (see render.yaml).
    return request.client.host if request.client else "unknown"


def check(bucket: str, key: str) -> None:
    """Record a hit; raise 429 with Retry-After if the bucket is full."""
    if not get_settings().rate_limit_enabled:
        return
    limit, window = LIMITS[bucket]
    now = time.monotonic()
    k = f"{bucket}:{key}"
    with _lock:
        q = _hits[k]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            retry = int(window - (now - q[0])) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many requests. Please wait {retry // 60 + 1 if retry >= 60 else retry}"
                       f"{' minutes' if retry >= 60 else ' seconds'} and try again.",
                headers={"Retry-After": str(retry)},
            )
        q.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
