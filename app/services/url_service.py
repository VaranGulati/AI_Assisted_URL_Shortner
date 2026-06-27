"""
URL shortening service.

Business logic for creating, retrieving, listing, and deleting short URLs.
Handles duplicate detection, short code generation, caching, and validation.
"""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import (
    AliasTakenError,
    ForbiddenError,
    InvalidURLError,
    URLNotFoundError,
)
from app.core.redis import CacheManager
from app.repositories.url_repository import URLRepository
from app.schemas.url import URLListResponse, URLResponse
from app.services.shortcode_generator import ShortCodeGenerator
from app.services.url_validator import URLValidator

logger = logging.getLogger(__name__)


class URLService:
    """
    Core business logic for URL shortening operations.

    Coordinates between URLRepository, ShortCodeGenerator,
    URLValidator, and CacheManager.
    """

    def __init__(
        self,
        url_repo: URLRepository,
        shortcode_gen: ShortCodeGenerator,
        url_validator: URLValidator,
        cache: CacheManager,
        db: AsyncSession,
    ):
        self.url_repo = url_repo
        self.shortcode_gen = shortcode_gen
        self.url_validator = url_validator
        self.cache = cache
        self.db = db
        self.settings = get_settings()

    async def create_short_url(
        self,
        original_url: str,
        user_id: UUID,
        custom_alias: str | None = None,
        expires_in_hours: int | None = None,
    ) -> URLResponse:
        """
        Create a new short URL.

        Flow:
        1. Validate the original URL (format, safety)
        2. Check for duplicates (idempotent for same user + URL)
        3. Generate or validate short code
        4. Persist to PostgreSQL
        5. Cache in Redis

        Args:
            original_url: The long URL to shorten.
            user_id: The authenticated user's ID.
            custom_alias: Optional custom short code.
            expires_in_hours: Optional TTL in hours.

        Returns:
            URLResponse with the created short URL.

        Raises:
            InvalidURLError: URL fails validation.
            AliasTakenError: Custom alias is already in use.
        """
        # 1. Validate URL
        is_valid, error_msg = self.url_validator.validate(original_url)
        if not is_valid:
            raise InvalidURLError(message=error_msg)

        # 2. Check for duplicate (same user + same URL → idempotent)
        existing = await self.url_repo.get_by_original_url_and_user(
            original_url, user_id
        )
        if existing and not custom_alias:
            logger.info(
                f"Returning existing URL for duplicate: {existing.short_code}"
            )
            return self._to_response(existing)

        # 3. Generate short code
        if custom_alias:
            if await self.url_repo.check_short_code_exists(custom_alias):
                raise AliasTakenError(custom_alias)
            short_code = custom_alias
            is_custom = True
        else:
            short_code = await self._generate_unique_code()
            is_custom = False

        # 4. Calculate expiration
        expires_at = None
        if expires_in_hours:
            expires_at = datetime.now(UTC) + timedelta(
                hours=expires_in_hours
            )

        # 5. Persist to database
        # [TRACE: EDITED] Wrapped creation in a try-except block to handle concurrent duplicate write race conditions gracefully using the unique index constraints of the database.
        from sqlalchemy.exc import IntegrityError
        try:
            url = await self.url_repo.create(
                short_code=short_code,
                original_url=original_url,
                user_id=user_id,
                is_custom_alias=is_custom,
                expires_at=expires_at,
            )
            # Flush to database session
            await self.db.flush()
        except IntegrityError:
            # Another request inserted the exact same URL concurrently. Rollback savepoint to clear the error state.
            await self.db.rollback()
            if is_custom:
                raise AliasTakenError(short_code)

            # Fetch the mapping written by the concurrent request
            existing_concurrent = await self.url_repo.get_by_original_url_and_user(
                original_url, user_id
            )
            if existing_concurrent:
                logger.info(
                    f"Resolved duplicate URL race condition idempotently: {existing_concurrent.short_code}"
                )
                return self._to_response(existing_concurrent)
            raise

        # 6. Cache in Redis
        await self.cache.set_url(
            short_code,
            original_url,
            expires_at.isoformat() if expires_at else None,
        )

        logger.info(f"Short URL created: {short_code} → {original_url[:80]}")
        return self._to_response(url)

    async def get_url_info(
        self, short_code: str, user_id: UUID
    ) -> URLResponse:
        """
        Get URL metadata. Only the owner can view.

        Raises:
            URLNotFoundError: Short code doesn't exist.
            ForbiddenError: User doesn't own the URL.
        """
        url = await self.url_repo.get_by_short_code(short_code)
        if not url:
            raise URLNotFoundError(short_code)
        if url.user_id != user_id:
            raise ForbiddenError()
        return self._to_response(url)

    async def list_user_urls(
        self, user_id: UUID, page: int, page_size: int
    ) -> URLListResponse:
        """Paginated list of the authenticated user's URLs."""
        offset = (page - 1) * page_size
        urls, total = await self.url_repo.list_by_user(
            user_id, offset, page_size
        )

        total_pages = (total + page_size - 1) // page_size  # ceil division

        return URLListResponse(
            items=[self._to_response(u) for u in urls],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def delete_url(self, short_code: str, user_id: UUID) -> None:
        """
        Soft-delete a URL. Only the owner can delete.

        Also invalidates the Redis cache for the short code.

        Raises:
            URLNotFoundError: Short code doesn't exist.
            ForbiddenError: User doesn't own the URL.
        """
        url = await self.url_repo.get_by_short_code(short_code)
        if not url:
            raise URLNotFoundError(short_code)
        if url.user_id != user_id:
            raise ForbiddenError()

        await self.url_repo.soft_delete(url)
        # [TRACE: EDITED] Added invalidation of analytics cache when URL is soft-deleted.
        await self.cache.delete_url(short_code)
        await self.cache.delete_analytics_cache(short_code)
        logger.info(f"Short URL deleted: {short_code}")

    async def _generate_unique_code(self) -> str:
        """
        Generate a unique short code using the hybrid strategy.

        Fetches the next value from the PostgreSQL sequence and passes
        it through the ShortCodeGenerator (Base62 + shuffle).
        """
        result = await self.db.execute(
            text("SELECT nextval('short_code_seq')")
        )
        sequence_val = result.scalar_one()
        return self.shortcode_gen.generate(sequence_val)

    def _to_response(self, url) -> URLResponse:
        """Convert an ORM URL model to a URLResponse schema."""
        return URLResponse(
            id=url.id,
            short_code=url.short_code,
            short_url=f"{self.settings.BASE_URL}/{url.short_code}",
            original_url=url.original_url,
            is_custom_alias=url.is_custom_alias,
            is_active=url.is_active,
            click_count=url.click_count,
            expires_at=url.expires_at,
            created_at=url.created_at,
        )
