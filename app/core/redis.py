"""
Redis connection manager and CacheManager.

Provides Redis initialization, shutdown, and a CacheManager class
for URL caching, rate limiting, and health checks with graceful degradation.
"""

import json
import logging
import time

import redis.asyncio as aioredis

from app.config import get_settings

logger = logging.getLogger(__name__)

# Module-level Redis client, initialized during app startup
redis_client: aioredis.Redis | None = None


async def init_redis() -> None:
    """Initialize the Redis connection pool."""
    global redis_client
    settings = get_settings()
    redis_client = aioredis.from_url(
        settings.REDIS_URL,
        max_connections=settings.REDIS_POOL_SIZE,
        decode_responses=True,
    )


async def close_redis() -> None:
    """Close the Redis connection pool."""
    global redis_client
    if redis_client:
        await redis_client.close()


def get_redis() -> aioredis.Redis:
    """FastAPI dependency: returns the Redis client instance."""
    return redis_client


class CacheManager:
    """
    Handles all Redis caching operations with graceful degradation.

    If Redis is unavailable, operations log warnings and return safe defaults
    instead of raising exceptions — ensuring the core redirect path is never blocked.
    """

    def __init__(self, redis: aioredis.Redis):
        self.redis = redis
        self.settings = get_settings()

    async def get_url(self, short_code: str) -> dict | None:
        """
        Get a cached URL mapping.

        Returns None on cache miss or Redis failure (graceful degradation).
        """
        try:
            data = await self.redis.get(f"url:{short_code}")
            return json.loads(data) if data else None
        except Exception as e:
            logger.warning(f"Redis GET failed for url:{short_code}: {e}")
            return None

    async def set_url(
        self,
        short_code: str,
        original_url: str,
        expires_at: str | None = None,
    ) -> None:
        """Cache a URL mapping with TTL."""
        try:
            payload = json.dumps({
                "original_url": original_url,
                "expires_at": expires_at,
            })
            # [TRACE: EDITED] Changed from deprecated setex method to standard set(..., ex=ttl) to eliminate runtime warnings.
            ttl = self.settings.REDIS_URL_CACHE_TTL
            await self.redis.set(f"url:{short_code}", payload, ex=ttl)
        except Exception as e:
            logger.warning(f"Redis SET failed for url:{short_code}: {e}")

    async def delete_url(self, short_code: str) -> None:
        """Invalidate a cached URL mapping."""
        try:
            await self.redis.delete(f"url:{short_code}")
        except Exception as e:
            logger.warning(f"Redis DELETE failed for url:{short_code}: {e}")

    # [TRACE: ADDED] Analytics caching layer to prevent heavy aggregation queries from hitting MongoDB repeatedly.
    async def get_analytics_cache(self, short_code: str) -> dict | None:
        """Get cached analytics data. Returns None on miss or Redis failure."""
        try:
            data = await self.redis.get(f"analytics:{short_code}")
            return json.loads(data) if data else None
        except Exception as e:
            logger.warning(f"Redis GET failed for analytics:{short_code}: {e}")
            return None

    async def set_analytics_cache(self, short_code: str, payload: dict, ttl_seconds: int = 300) -> None:
        """Cache compiled analytics metrics with a short TTL (default 5 minutes)."""
        try:
            # Deprecation fix: Use set with ex parameter instead of deprecated setex
            await self.redis.set(f"analytics:{short_code}", json.dumps(payload), ex=ttl_seconds)
        except Exception as e:
            logger.warning(f"Redis SET failed for analytics:{short_code}: {e}")

    async def delete_analytics_cache(self, short_code: str) -> None:
        """Invalidate the analytics cache (e.g. when link is deleted)."""
        try:
            await self.redis.delete(f"analytics:{short_code}")
        except Exception as e:
            logger.warning(f"Redis DELETE failed for analytics:{short_code}: {e}")

    async def check_rate_limit(
        self, key: str, limit: int, window: int
    ) -> tuple[bool, int]:
        """
        Sliding window rate limiter using Redis INCR + EXPIRE.

        Returns:
            (is_allowed, remaining_requests)

        On Redis failure, fails open (allows the request).
        """
        try:
            pipe = self.redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, window)
            results = await pipe.execute()
            current_count = results[0]
            remaining = max(0, limit - current_count)
            return current_count <= limit, remaining
        except Exception as e:
            logger.warning(f"Rate limit check failed for {key}: {e}")
            return True, limit  # Fail open

    async def health_check(self) -> tuple[bool, float]:
        """
        Check Redis connectivity.

        Returns:
            (is_healthy, latency_ms)
        """
        try:
            start = time.monotonic()
            await self.redis.ping()
            latency = (time.monotonic() - start) * 1000
            return True, round(latency, 2)
        except Exception:
            return False, 0.0
