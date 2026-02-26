import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory rate limiter for auth endpoints."""

    def __init__(self, app):
        super().__init__(app)
        self.window_seconds = 60
        self.max_requests = settings.AUTH_RATE_LIMIT_PER_MINUTE
        self.buckets: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def _target_path(path: str) -> bool:
        return path in {
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/refresh",
        }

    def _client_key(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for", "")
        ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        return f"{ip}:{request.url.path}"

    def _allow(self, key: str) -> bool:
        now = time.time()
        bucket = self.buckets[key]

        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            return False

        bucket.append(now)
        return True

    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.RATE_LIMIT_ENABLED or not self._target_path(request.url.path):
            return await call_next(request)

        key = self._client_key(request)
        if not self._allow(key):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please retry later."},
            )

        return await call_next(request)
