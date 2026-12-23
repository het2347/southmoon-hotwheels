import functools
import time
from collections import defaultdict, deque
from threading import Lock
from flask import request
from utils.responses import fail

_buckets: dict[str, deque] = defaultdict(deque)
_lock = Lock()


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def rate_limit(max_requests: int = 10, window_seconds: int = 60, key_prefix: str = "rl"):
    """Lightweight in-memory rate limiter for auth, OTP, and password reset endpoints."""

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            now = time.time()
            key = f"{key_prefix}:{get_client_ip()}"
            with _lock:
                q = _buckets[key]
                cutoff = now - window_seconds
                while q and q[0] < cutoff:
                    q.popleft()
                if len(q) >= max_requests:
                    retry_after = int(window_seconds - (now - q[0])) + 1
                    return fail(
                        f"Too many requests. Please try again in {retry_after} seconds.",
                        429,
                        code="RATE_LIMITED",
                    )
                q.append(now)
            return fn(*args, **kwargs)

        return wrapper

    return decorator
