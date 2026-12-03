"""
In-Memory Sliding Window Rate Limiter for JalSetu FastAPI Backend.
Enforces request rate limits on sensitive endpoints (e.g. login, grievance, public checks)
to protect against brute-force and resource exhaustion attacks.
"""

import time
from collections import defaultdict
from typing import Dict, List, Tuple
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

class InMemoryRateLimiter:
    """
    Sliding window log rate limiter per client IP.
    """
    def __init__(self):
        # Maps (ip, endpoint_prefix) -> list of request timestamps
        self.requests: Dict[Tuple[str, str], List[float]] = defaultdict(list)
        # Custom limits: endpoint_prefix -> (max_requests, window_seconds)
        self.endpoint_limits: Dict[str, Tuple[int, int]] = {
            "/api/v1/auth/login": (10, 60),            # 10 attempts per minute
            "/api/v1/grievances": (30, 60),            # 30 submissions per minute
            "/api/v1/supply-checks/verify": (60, 60),  # 60 daily checks per minute
            "/api/v1/reports": (40, 60),               # 40 report downloads per minute
            "/api/ai": (20, 60),                       # 20 AI requests per minute per IP
            "/api/v1/ai": (20, 60),                    # 20 AI requests per minute per IP
            "default": (200, 60)                       # 200 general requests per minute
        }
        # Per-user AI rate limit tracker: (user_id) -> list of timestamps
        self.user_ai_requests: Dict[str, List[float]] = defaultdict(list)

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "127.0.0.1"

    def is_rate_limited(self, request: Request) -> Tuple[bool, int, int]:
        """
        Checks if the incoming request exceeds its rate limit.
        Returns: (is_limited, retry_after_seconds, max_allowed)
        """
        # Bypass for test clients that pass bypass header or testing mode
        if request.headers.get("X-Test-Bypass-Rate-Limit") == "true":
            return False, 0, 9999

        path = request.url.path
        client_ip = self._get_client_ip(request)

        # Match most specific endpoint prefix
        matched_prefix = "default"
        for prefix in self.endpoint_limits.keys():
            if prefix != "default" and path.startswith(prefix):
                matched_prefix = prefix
                break

        max_requests, window_seconds = self.endpoint_limits[matched_prefix]
        now = time.time()
        cutoff = now - window_seconds

        key = (client_ip, matched_prefix)
        # Clean timestamps older than window
        self.requests[key] = [ts for ts in self.requests[key] if ts > cutoff]

        if len(self.requests[key]) >= max_requests:
            oldest_ts = self.requests[key][0]
            retry_after = int(window_seconds - (now - oldest_ts)) + 1
            return True, retry_after, max_requests

        self.requests[key].append(now)
        return False, 0, max_requests

    def check_ai_user_rate_limit(self, user_key: str, max_requests: int = 20, window_seconds: int = 60) -> Tuple[bool, int]:
        """Enforces per-user sliding window limit for AI endpoints."""
        now = time.time()
        cutoff = now - window_seconds
        self.user_ai_requests[user_key] = [ts for ts in self.user_ai_requests[user_key] if ts > cutoff]
        if len(self.user_ai_requests[user_key]) >= max_requests:
            oldest_ts = self.user_ai_requests[user_key][0]
            retry_after = int(window_seconds - (now - oldest_ts)) + 1
            return True, retry_after
        self.user_ai_requests[user_key].append(now)
        return False, 0

rate_limiter = InMemoryRateLimiter()

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Only rate limit API routes and mutations/sensitive gets
        if request.url.path.startswith("/api/v1") or request.url.path.startswith("/api/ai"):
            is_limited, retry_after, max_allowed = rate_limiter.is_rate_limited(request)
            if is_limited:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": f"Rate limit exceeded. Maximum {max_allowed} requests per window allowed. Please try again in {retry_after} seconds.",
                        "retry_after_seconds": retry_after
                    },
                    headers={"Retry-After": str(retry_after)}
                )

        response = await call_next(request)
        return response
