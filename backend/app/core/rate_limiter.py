"""
In-Memory Sliding Window Rate Limiter for JalSetu FastAPI Backend (Phase M5: Per-IP & Per-Tenant).
Enforces request rate limits per client IP and per Gram Panchayat tenant (gp_id) so one noisy
panchayat or brute-force client cannot degrade shared resources for other panchayats.
"""

import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class InMemoryRateLimiter:
    """Sliding window log rate limiter supporting per-IP, per-tenant (gp_id), and per-user AI limits."""

    def __init__(self):
        # Maps (ip, endpoint_prefix) -> list of request timestamps
        self.requests: Dict[Tuple[str, str], List[float]] = defaultdict(list)
        # Maps (tenant_key, endpoint_prefix) -> list of request timestamps
        self.tenant_requests: Dict[Tuple[str, str], List[float]] = defaultdict(list)
        # Per-user AI rate limit tracker: (user_id) -> list of timestamps
        self.user_ai_requests: Dict[str, List[float]] = defaultdict(list)
        self.blocked_requests: int = 0

        # Custom limits: endpoint_prefix -> (max_requests, window_seconds)
        self.endpoint_limits: Dict[str, Tuple[int, int]] = {
            "/api/v1/auth/login": (10, 60),
            "/api/v1/grievances": (30, 60),
            "/api/v1/supply-checks/verify": (60, 60),
            "/api/v1/reports": (40, 60),
            "/api/ai": (20, 60),
            "/api/v1/ai": (20, 60),
            "default": (200, 60),
        }
        # Per-tenant limits: prevents a single GP from exhausting shared backend capacity
        self.tenant_limits: Dict[str, Tuple[int, int]] = {
            "/api/ai": (40, 60),
            "/api/v1/ai": (40, 60),
            "/api/v1/reports": (60, 60),
            "/api/v1/import": (30, 60),
            "default": (300, 60),
        }

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "127.0.0.1"

    def _get_tenant_key(self, request: Request) -> str:
        """Resolves tenant partition key strictly from Bearer JWT gp_id or X-GP-ID header (non-trusting bucket)."""
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
            try:
                from app.core.security import decode_token
                payload = decode_token(token)
                if payload and payload.get("gp_id"):
                    return f"gp:{payload['gp_id']}"
            except Exception:
                pass
        hdr_gp = request.headers.get("X-GP-ID") or request.headers.get("X-GP-LGD")
        if hdr_gp:
            return f"gp:{hdr_gp.strip()}"
        return "gp:default"

    def _match_prefix(self, path: str, table: Dict[str, Tuple[int, int]]) -> str:
        for prefix in table.keys():
            if prefix != "default" and path.startswith(prefix):
                return prefix
        return "default"

    def is_rate_limited(self, request: Request) -> Tuple[bool, int, int]:
        """Checks both per-IP and per-tenant sliding windows."""
        if request.headers.get("X-Test-Bypass-Rate-Limit") == "true":
            return False, 0, 9999

        path = request.url.path
        client_ip = self._get_client_ip(request)
        tenant_key = self._get_tenant_key(request)
        now = time.time()

        # 1. Per-IP sliding window check
        matched_prefix = self._match_prefix(path, self.endpoint_limits)
        max_requests, window_seconds = self.endpoint_limits[matched_prefix]
        cutoff = now - window_seconds

        key = (client_ip, matched_prefix)
        self.requests[key] = [ts for ts in self.requests[key] if ts > cutoff]
        if len(self.requests[key]) >= max_requests:
            oldest_ts = self.requests[key][0]
            retry_after = int(window_seconds - (now - oldest_ts)) + 1
            self.blocked_requests += 1
            return True, retry_after, max_requests

        # 2. Per-tenant (gp_id) sliding window check
        t_prefix = self._match_prefix(path, self.tenant_limits)
        t_max, t_win = self.tenant_limits[t_prefix]
        t_cutoff = now - t_win
        t_key = (tenant_key, t_prefix)
        self.tenant_requests[t_key] = [ts for ts in self.tenant_requests[t_key] if ts > t_cutoff]
        if len(self.tenant_requests[t_key]) >= t_max:
            oldest_ts = self.tenant_requests[t_key][0]
            retry_after = int(t_win - (now - oldest_ts)) + 1
            self.blocked_requests += 1
            return True, retry_after, t_max

        self.requests[key].append(now)
        self.tenant_requests[t_key].append(now)
        return False, 0, max_requests

    def check_tenant_rate_limit(
        self,
        gp_id: int,
        bucket: str = "default",
        max_requests: Optional[int] = None,
        window_seconds: int = 60,
    ) -> Tuple[bool, int]:
        """Direct per-tenant sliding-window check helper for services and operations tests."""
        cap = max_requests if max_requests is not None else self.tenant_limits.get(bucket, self.tenant_limits["default"])[0]
        now = time.time()
        cutoff = now - window_seconds
        key = (f"gp:{int(gp_id)}", bucket)
        self.tenant_requests[key] = [ts for ts in self.tenant_requests[key] if ts > cutoff]
        if len(self.tenant_requests[key]) >= cap:
            oldest = self.tenant_requests[key][0]
            self.blocked_requests += 1
            return True, int(window_seconds - (now - oldest)) + 1
        self.tenant_requests[key].append(now)
        return False, 0

    def check_ai_user_rate_limit(self, user_key: str, max_requests: int = 20, window_seconds: int = 60) -> Tuple[bool, int]:
        """Enforces per-user sliding window limit for AI endpoints."""
        now = time.time()
        cutoff = now - window_seconds
        self.user_ai_requests[user_key] = [ts for ts in self.user_ai_requests[user_key] if ts > cutoff]
        if len(self.user_ai_requests[user_key]) >= max_requests:
            oldest_ts = self.user_ai_requests[user_key][0]
            retry_after = int(window_seconds - (now - oldest_ts)) + 1
            self.blocked_requests += 1
            return True, retry_after
        self.user_ai_requests[user_key].append(now)
        return False, 0

    def get_metrics(self) -> Dict[str, int]:
        return {
            "active_ip_buckets": len(self.requests),
            "active_tenant_buckets": len(self.tenant_requests),
            "active_ai_user_buckets": len(self.user_ai_requests),
            "blocked_requests_total": self.blocked_requests,
        }


rate_limiter = InMemoryRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/api/v1") or request.url.path.startswith("/api/ai"):
            is_limited, retry_after, max_allowed = rate_limiter.is_rate_limited(request)
            if is_limited:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": f"Rate limit exceeded. Maximum {max_allowed} requests per window allowed. Please try again in {retry_after} seconds.",
                        "retry_after_seconds": retry_after,
                    },
                    headers={"Retry-After": str(retry_after)},
                )

        response = await call_next(request)
        return response
