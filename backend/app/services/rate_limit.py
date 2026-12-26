"""Thread-safe in-memory sliding-window API rate limiting.

Note on multi-worker / multi-instance deployments (e.g., Render):
This limiter stores request timestamps in process memory, which is shared across
all async requests in a single Uvicorn worker. If scaled to multiple workers or
multiple instances, replace the store with a shared backend (e.g., Redis /
Render Key Value) so rate limits are enforced globally across processes.
"""

from collections import deque
import ipaddress
import math
import os
import threading
import time
from typing import Callable

from fastapi import Depends, HTTPException, Request, status

from app.services.security import get_current_user

_MAX_TRACKED_KEYS = 10_000


def _parse_bool_env(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes")


def _parse_positive_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
        return value if value >= 1 else default
    except ValueError:
        return default


def is_rate_limiting_enabled() -> bool:
    return _parse_bool_env("RATE_LIMIT_ENABLED", "true")


def get_client_ip(request: Request) -> str:
    """Resolve client IP safely with optional trusted proxy header handling.

    When TRUST_PROXY_HEADERS is enabled (e.g., on Render), selects the
    TRUSTED_PROXY_COUNT-th valid IP from the RIGHT side of X-Forwarded-For so
    client-supplied leftmost spoofed values are ignored.
    """
    fallback = request.client.host if request.client and request.client.host else "unknown"
    if not _parse_bool_env("TRUST_PROXY_HEADERS", "false"):
        return fallback

    forwarded = request.headers.get("x-forwarded-for", "")
    if not forwarded.strip():
        return fallback

    proxy_count = _parse_positive_int_env("TRUSTED_PROXY_COUNT", 1)
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if len(parts) < proxy_count:
        return fallback

    candidate = parts[-proxy_count]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return fallback


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window counter backed by monotonic timestamps."""

    def __init__(self, time_fn: Callable[[], float] = time.monotonic) -> None:
        self._time_fn = time_fn
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Record an attempt if allowed. Returns (allowed, retry_after_seconds)."""
        now = self._time_fn()
        cutoff = now - window_seconds

        with self._lock:
            # Opportunistic cleanup to keep in-memory state bounded
            if len(self._buckets) > _MAX_TRACKED_KEYS:
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff
                ]
                for k in stale_keys:
                    self._buckets.pop(k, None)

            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, math.ceil((oldest + window_seconds) - now))
                return False, retry_after

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def _raise_too_many_requests(retry_after: int) -> None:
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many requests. Please try again later.",
        headers={"Retry-After": str(retry_after)},
    )


def rate_limit_by_ip(
    scope: str,
    limit: int,
    window_seconds: int = 60,
) -> Callable:
    """FastAPI dependency enforcing a per-IP sliding-window limit."""

    def _dependency(request: Request) -> None:
        if not is_rate_limiting_enabled():
            return
        client_ip = get_client_ip(request)
        key = f"{scope}:ip:{client_ip}"
        allowed, retry_after = rate_limiter.check(key, limit, window_seconds)
        if not allowed:
            _raise_too_many_requests(retry_after)

    return _dependency


def rate_limit_by_user(
    scope: str,
    limit: int,
    window_seconds: int = 60,
) -> Callable:
    """FastAPI dependency enforcing a per-authenticated-user sliding-window limit."""

    def _dependency(user=Depends(get_current_user)) -> None:
        if not is_rate_limiting_enabled():
            return
        key = f"{scope}:user:{user.id}"
        allowed, retry_after = rate_limiter.check(key, limit, window_seconds)
        if not allowed:
            _raise_too_many_requests(retry_after)

    return _dependency
