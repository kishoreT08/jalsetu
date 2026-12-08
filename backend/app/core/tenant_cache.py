"""
Thread-safe tenant-keyed TTL cache for JalSetu (Phase M5).

Every cache key strictly embeds the tenant namespace (e.g. 'gp:1' or 'scope:block:2')
so precomputed summaries, indicator insights, and rollups can NEVER leak across tenants.
"""

import threading
import time
from typing import Any, Dict, Optional, Tuple


class TenantScopedCache:
    """In-memory TTL cache partitioned strictly by tenant namespace."""

    def __init__(self, default_ttl_seconds: int = 300):
        self._default_ttl = default_ttl_seconds
        self._lock = threading.Lock()
        self._store: Dict[Tuple[str, str, str], Tuple[float, Any]] = {}
        self._hits = 0
        self._misses = 0

    @staticmethod
    def gp_partition(gp_id: int) -> str:
        return f"gp:{int(gp_id)}"

    @staticmethod
    def scope_partition(scope_level: str, scope_id: int) -> str:
        return f"scope:{scope_level}:{int(scope_id)}"

    def get(self, partition: str, namespace: str, key: str) -> Optional[Any]:
        now = time.time()
        full_key = (partition, namespace, key)
        with self._lock:
            entry = self._store.get(full_key)
            if not entry:
                self._misses += 1
                return None
            expires_at, value = entry
            if now > expires_at:
                del self._store[full_key]
                self._misses += 1
                return None
            self._hits += 1
            return value

    def set(
        self,
        partition: str,
        namespace: str,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None,
    ) -> None:
        ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl
        full_key = (partition, namespace, key)
        with self._lock:
            self._store[full_key] = (time.time() + ttl, value)

    def invalidate_gp(self, gp_id: int) -> int:
        prefix = self.gp_partition(gp_id)
        removed = 0
        with self._lock:
            keys_to_del = [
                k for k in self._store.keys()
                if k[0] == prefix or k[0].startswith("scope:")
            ]
            for k in keys_to_del:
                del self._store[k]
                removed += 1
        return removed

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "entries": len(self._store),
                "hits": self._hits,
                "misses": self._misses,
            }


tenant_cache = TenantScopedCache(default_ttl_seconds=300)
