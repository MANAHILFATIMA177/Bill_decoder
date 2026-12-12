"""Visitor sessions, rate limiting and security headers."""
import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, Response

from .settings import Settings


def owner_for(token: str) -> str:
    """Only a hash of the session token is stored, so a database leak does not expose live sessions."""
    return hashlib.sha256(token.encode()).hexdigest()


def get_owner(request: Request, response: Response) -> str:
    """Anonymous per-browser identity: an unguessable cookie. Bills are only visible to their uploader."""
    s: Settings = request.app.state.settings
    token = request.cookies.get(s.cookie_name)
    if not token or len(token) < 32:
        token = secrets.token_urlsafe(32)
        response.set_cookie(s.cookie_name, token, max_age=60 * 60 * 24 * 365, httponly=True,
                            samesite="lax", secure=request.url.scheme == "https", path="/")
        request.state.new_token = token
    return owner_for(token)


class RateLimiter:
    """Sliding-window limiter, per process. Good enough for a single instance; use a shared store to scale out."""

    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> float:
        """Return 0 if allowed, otherwise the number of seconds to wait."""
        if self.limit <= 0:
            return 0.0
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return max(1.0, q[0] + self.window - now)
            q.append(now)
            if len(self._hits) > 5000:  # drop idle keys so memory stays bounded
                for k in [k for k, v in self._hits.items() if not v or v[-1] <= now - self.window]:
                    del self._hits[k]
        return 0.0


def enforce_rate_limit(request: Request, owner: str) -> None:
    ip = request.client.host if request.client else "unknown"
    limiter: RateLimiter = request.app.state.limiter
    for key in (f"o:{owner}", f"ip:{ip}"):
        wait = limiter.check(key)
        if wait:
            raise HTTPException(429, "You are going a little fast. Please wait a moment and try again.",
                                headers={"Retry-After": str(int(wait) + 1)})


CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


def security_headers(request: Request, response: Response, production: bool) -> None:
    h = response.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "no-referrer")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        h.setdefault("Content-Security-Policy", CSP)
    if production and request.url.scheme == "https":
        h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/api/"):
        h.setdefault("Cache-Control", "no-store")  # bill data must never sit in a shared cache
