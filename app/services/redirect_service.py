"""
Redirect service — the hot path.

Resolves short codes to original URLs with minimal latency.
Uses cache-first strategy: Redis → PostgreSQL fallback.
Click counting is done asynchronously to avoid adding latency.
"""

# [TRACE: ADDED] Import click tracking models and hash helper for Phase 2 NoSQL logging.
import hashlib
import logging
from datetime import UTC, datetime

from app.core.exceptions import URLExpiredError, URLNotFoundError
from app.core.redis import CacheManager
from app.models.click import ClickLog
from app.repositories.click_repository import ClickRepository
from app.repositories.url_repository import URLRepository

logger = logging.getLogger(__name__)


class RedirectService:
    """
    Handles the redirect hot path with cache-first resolution.

    Performance target: p99 < 50ms for redirect resolution.
    """

    # [TRACE: EDITED] Added ClickRepository dependency to write click logs into MongoDB NoSQL database.
    def __init__(self, url_repo: URLRepository, cache: CacheManager, click_repo: ClickRepository):
        self.url_repo = url_repo
        self.cache = cache
        self.click_repo = click_repo

    async def resolve(self, short_code: str) -> str:
        """
        Resolve a short code to the original URL.

        Flow:
        1. Check Redis cache (p99 < 1ms)
        2. On miss, query PostgreSQL
        3. Validate not expired
        4. Populate cache on miss
        5. Return original URL

        Args:
            short_code: The short code from the URL path.

        Returns:
            The original long URL to redirect to.

        Raises:
            URLNotFoundError: Short code doesn't exist.
            URLExpiredError: Short URL has expired.
        """
        # 1. Cache lookup
        cached = await self.cache.get_url(short_code)
        if cached:
            expires_at_str = cached.get("expires_at")
            if expires_at_str:
                expires_at = datetime.fromisoformat(expires_at_str)
                # [TRACE: EDITED] Convert naive datetime from ISO parse to timezone-aware UTC before comparison.
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=UTC)
                if expires_at < datetime.now(UTC):
                    await self.cache.delete_url(short_code)
                    raise URLExpiredError(short_code)
            return cached["original_url"]

        # 2. Database lookup (cache miss)
        url = await self.url_repo.get_by_short_code(short_code)
        if not url:
            raise URLNotFoundError(short_code)

        # 3. Check expiration
        # [TRACE: EDITED] Convert database naive datetime to timezone-aware UTC to prevent comparisons crashes in SQLite.
        if url.expires_at:
            expires_at = url.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            if expires_at < datetime.now(UTC):
                raise URLExpiredError(short_code)

        # 4. Populate cache for future requests
        await self.cache.set_url(
            short_code,
            url.original_url,
            url.expires_at.isoformat() if url.expires_at else None,
        )

        return url.original_url

    # [TRACE: EDITED] Updated record_click to accept IP, UA, and Referrer, log to MongoDB click collection, and hash client IP.
    async def record_click(
        self,
        short_code: str,
        ip_address: str,
        user_agent: str | None = None,
        referrer: str | None = None,
    ) -> None:
        """
        Increment click count in PostgreSQL and insert structured click document into MongoDB.

        Called asynchronously (fire-and-forget) to keep redirect latency low.
        """
        try:
            # 1. Atomic increment of total click counter in Postgres SQL
            await self.url_repo.increment_click_count(short_code)
        except Exception as e:
            logger.error(
                f"Failed to increment SQL click count for {short_code}: {e}"
            )

        try:
            # 2. Anonymize IP address via SHA-256 hash (Security consideration: Never store raw IP logs)
            ip_hash = hashlib.sha256(ip_address.encode("utf-8")).hexdigest()

            # 3. Simple, fast User-Agent classification
            platform, browser = self._parse_user_agent(user_agent)

            # 4. Mock IP geolocation lookup (in real prod, use GeoIP2 database / Cloudflare headers)
            country = self._resolve_country_stub(ip_address)

            # 5. Build and insert MongoDB ClickLog document
            click_log = ClickLog(
                short_code=short_code,
                ip_hash=ip_hash,
                referrer=referrer,
                user_agent=user_agent,
                country=country,
                device_platform=platform,
                browser=browser,
            )
            await self.click_repo.log_click(click_log)
        except Exception as e:
            logger.error(
                f"Failed to write MongoDB NoSQL click log for {short_code}: {e}"
            )

    @staticmethod
    def _parse_user_agent(ua_string: str | None) -> tuple[str, str]:
        """Classifies device platform and browser from a User-Agent header."""
        if not ua_string:
            return "Unknown", "Unknown"

        ua = ua_string.lower()

        # Classify Device Platform
        if "ipad" in ua or "tablet" in ua:
            platform = "Tablet"
        elif "mobile" in ua or "iphone" in ua or "android" in ua:
            platform = "Mobile"
        else:
            platform = "Desktop"

        # Classify Browser
        if "edge" in ua or "edg" in ua:
            browser = "Edge"
        elif "chrome" in ua:
            browser = "Chrome"
        elif "safari" in ua:
            browser = "Safari"
        elif "firefox" in ua:
            browser = "Firefox"
        elif "opera" in ua or "opr" in ua:
            browser = "Opera"
        else:
            browser = "Other"

        return platform, browser

    @staticmethod
    def _resolve_country_stub(ip_address: str) -> str:
        """Helper to simulate IP to country geolocation."""
        if ip_address == "127.0.0.1" or ip_address == "localhost":
            return "Localhost"
        # Deterministically assign US/IN/GB based on IP length/modulo as a mock lookup
        val = len(ip_address) % 3
        return ["US", "IN", "GB"][val]
