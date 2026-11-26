"""API authentication, public demonstration isolation, and sliding-window rate limiting."""

from collections import defaultdict, deque
import hmac
import time
import threading
from typing import Deque, Dict, Optional
from fastapi import HTTPException, Request, status

from forge.core.config import settings
from forge.api.manager import DEMO_DIR, execution_manager


def is_public_demo_run(run_id: str) -> bool:
    """Return True strictly when run_id matches a committed public demonstration directory."""
    if not run_id or not DEMO_DIR.exists():
        return False
    clean_id = execution_manager.sanitize_run_id(run_id)
    candidate = DEMO_DIR / clean_id
    return candidate.exists() and candidate.is_dir()


def _extract_presented_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok
    alt = request.headers.get("X-Forge-Token", "").strip()
    return alt or None


def auth_is_active() -> bool:
    """Return True when bearer auth is configured or explicitly required."""
    return bool(settings.forge_require_auth or (settings.forge_api_token and settings.forge_api_token.strip()))


def _assert_auth_properly_configured() -> Optional[str]:
    configured = (settings.forge_api_token or "").strip()
    if settings.forge_require_auth and not configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is required by configuration (FORGE_REQUIRE_AUTH=true) but FORGE_API_TOKEN is not set.",
        )
    return configured or None


def is_request_authenticated(request: Request) -> bool:
    """Check whether caller supplied valid bearer token; fail closed if auth required without token."""
    configured = _assert_auth_properly_configured()
    if not configured:
        return True
    presented = _extract_presented_token(request)
    if not presented:
        return False
    return hmac.compare_digest(presented.encode("utf-8"), configured.encode("utf-8"))


def verify_mutation_auth(request: Request) -> None:
    """Enforce authentication on mutation and LLM inference endpoints when auth is enabled/required."""
    configured = _assert_auth_properly_configured()
    if not configured:
        return
    if not is_request_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token or X-Forge-Token header.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_run_read_auth(run_id: str, request: Request) -> None:
    """Allow anonymous reads ONLY for public demonstration runs; protect private runs/chats/artifacts."""
    if is_public_demo_run(run_id):
        return
    configured = _assert_auth_properly_configured()
    if not configured:
        return
    if not is_request_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to inspect private run artifacts or chat transcripts.",
            headers={"WWW-Authenticate": "Bearer"},
        )


class SlidingWindowRateLimiter:
    """Per-IP sliding 60-second window rate limiter protecting expensive LLM routes."""

    def __init__(self):
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, request: Request, bucket: str = "llm") -> None:
        limit = int(settings.rate_limit_requests_per_min or 0)
        if limit <= 0:
            return
        client_host = request.client.host if request.client else "unknown"
        key = f"{bucket}:{client_host}"
        now = time.monotonic()
        cutoff = now - 60.0

        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(60 - (now - q[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded ({limit} requests/min). Please retry after {retry_after}s.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)


rate_limiter = SlidingWindowRateLimiter()
