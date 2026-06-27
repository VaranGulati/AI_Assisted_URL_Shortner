"""
Rate limiting dependency.

Uses Redis sliding window counter to enforce per-endpoint rate limits.
Configurable limits for different endpoint categories.
"""

from fastapi import Depends, Request

from app.api.deps import get_cache_manager
from app.config import get_settings
from app.core.exceptions import RateLimitError
from app.core.redis import CacheManager


class RateLimiter:
    """
    FastAPI dependency for rate limiting.

    Usage:
        @router.post("/endpoint", dependencies=[Depends(shorten_rate_limit)])
        async def my_endpoint(): ...
    """

    def __init__(self, requests_per_minute: int):
        self.limit = requests_per_minute

    async def __call__(
        self,
        request: Request,
        cache: CacheManager = Depends(get_cache_manager),
    ) -> None:
        settings = get_settings()

        # Identify the caller: user ID if authenticated, else client IP
        user = getattr(request.state, "user", None)
        if user:
            identifier = f"user:{user['id']}"
        else:
            client_host = (
                request.client.host if request.client else "unknown"
            )
            identifier = f"ip:{client_host}"

        # Build rate limit key
        endpoint = request.url.path
        key = f"rate:{identifier}:{endpoint}"

        is_allowed, remaining = await cache.check_rate_limit(
            key, self.limit, settings.RATE_LIMIT_WINDOW_SECONDS
        )

        # Set rate limit info on request state for response headers
        request.state.rate_limit_limit = self.limit
        request.state.rate_limit_remaining = remaining

        if not is_allowed:
            raise RateLimitError(
                retry_after=settings.RATE_LIMIT_WINDOW_SECONDS
            )


# Pre-configured rate limiters for different endpoint categories
shorten_rate_limit = RateLimiter(requests_per_minute=100)
redirect_rate_limit = RateLimiter(requests_per_minute=500)
auth_rate_limit = RateLimiter(requests_per_minute=10)
