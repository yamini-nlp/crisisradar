import json
from typing import Any

import redis.asyncio as aioredis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_redis_client: aioredis.Redis | None = None


def get_redis_client() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            str(settings.REDIS_URL),
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
        )
    return _redis_client


class CacheService:
    def __init__(self, prefix: str = "cr", default_ttl: int | None = None):
        self._prefix = prefix
        self._default_ttl = default_ttl or settings.REDIS_CACHE_TTL
        self._client = get_redis_client()

    def _make_key(self, key: str) -> str:
        return f"{self._prefix}:{key}"

    async def get(self, key: str) -> Any | None:
        try:
            raw = await self._client.get(self._make_key(key))
            if raw is None:
                return None
            return json.loads(raw)
        except Exception as exc:
            logger.warning("cache_get_failed", key=key, error=str(exc))
            return None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        try:
            serialized = json.dumps(value, default=str)
            await self._client.setex(
                self._make_key(key),
                ttl or self._default_ttl,
                serialized,
            )
            return True
        except Exception as exc:
            logger.warning("cache_set_failed", key=key, error=str(exc))
            return False

    async def delete(self, key: str) -> bool:
        try:
            await self._client.delete(self._make_key(key))
            return True
        except Exception as exc:
            logger.warning("cache_delete_failed", key=key, error=str(exc))
            return False

    async def exists(self, key: str) -> bool:
        try:
            return bool(await self._client.exists(self._make_key(key)))
        except Exception:
            return False

    async def invalidate_pattern(self, pattern: str) -> int:
        try:
            keys = await self._client.keys(self._make_key(pattern))
            if keys:
                return await self._client.delete(*keys)
            return 0
        except Exception as exc:
            logger.warning("cache_invalidate_failed", pattern=pattern, error=str(exc))
            return 0

    async def get_or_set(self, key: str, factory, ttl: int | None = None) -> Any:
        cached = await self.get(key)
        if cached is not None:
            return cached
        value = await factory()
        if value is not None:
            await self.set(key, value, ttl)
        return value

    async def increment(self, key: str, amount: int = 1) -> int:
        try:
            return await self._client.incrby(self._make_key(key), amount)
        except Exception:
            return 0

    async def set_with_lock(
        self, key: str, value: Any, ttl: int | None = None, lock_ttl: int = 5
    ) -> bool:
        lock_key = f"lock:{self._make_key(key)}"
        try:
            acquired = await self._client.set(lock_key, "1", nx=True, ex=lock_ttl)
            if not acquired:
                return False
            result = await self.set(key, value, ttl)
            await self._client.delete(lock_key)
            return result
        except Exception as exc:
            logger.warning("cache_lock_failed", key=key, error=str(exc))
            return False


events_cache = CacheService(prefix="cr:events", default_ttl=30)
stats_cache = CacheService(prefix="cr:stats", default_ttl=60)
clusters_cache = CacheService(prefix="cr:clusters", default_ttl=300)
quality_cache = CacheService(prefix="cr:quality", default_ttl=120)
