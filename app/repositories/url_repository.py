"""Data access layer for URL entities."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.url import URL


class URLRepository:
    """
    Repository for URL CRUD operations.

    Handles all database interactions for URL mappings including
    creation, lookup, pagination, soft-delete, and click counting.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        short_code: str,
        original_url: str,
        user_id: UUID,
        is_custom_alias: bool = False,
        expires_at: datetime | None = None,
    ) -> URL:
        """Insert a new URL mapping."""
        url = URL(
            short_code=short_code,
            original_url=original_url,
            user_id=user_id,
            is_custom_alias=is_custom_alias,
            expires_at=expires_at,
        )
        self.db.add(url)
        await self.db.flush()
        return url

    async def get_by_short_code(self, short_code: str) -> URL | None:
        """
        Fetch an active URL by its short code.

        Used by the redirect service for the hot path and by
        the URL service for metadata retrieval.
        """
        result = await self.db.execute(
            select(URL).where(
                URL.short_code == short_code,
                URL.is_active.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_original_url_and_user(
        self, original_url: str, user_id: UUID
    ) -> URL | None:
        """
        Check for duplicates: same user + same original URL.

        Supports idempotent URL creation — if the same user submits
        the same URL again, we return the existing short URL.
        """
        result = await self.db.execute(
            select(URL).where(
                URL.original_url == original_url,
                URL.user_id == user_id,
                URL.is_active.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self, user_id: UUID, offset: int, limit: int
    ) -> tuple[list[URL], int]:
        """
        Paginated list of active URLs for a user.

        Returns:
            Tuple of (url_list, total_count) for pagination metadata.
        """
        # Count query
        count_result = await self.db.execute(
            select(func.count(URL.id)).where(
                URL.user_id == user_id,
                URL.is_active.is_(True),
            )
        )
        total = count_result.scalar_one()

        # Data query with ordering and pagination
        result = await self.db.execute(
            select(URL)
            .where(URL.user_id == user_id, URL.is_active.is_(True))
            .order_by(URL.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        urls = list(result.scalars().all())
        return urls, total

    async def soft_delete(self, url: URL) -> None:
        """
        Soft-delete a URL by marking it inactive and recording deletion time.

        The short code is preserved to prevent reuse.
        """
        url.is_active = False
        url.deleted_at = datetime.now(UTC)
        await self.db.flush()

    async def increment_click_count(self, short_code: str) -> None:
        """
        Atomically increment the click count for a URL.

        Uses a SQL UPDATE with arithmetic to avoid read-modify-write races.
        """
        await self.db.execute(
            update(URL)
            .where(URL.short_code == short_code)
            .values(click_count=URL.click_count + 1)
        )
        await self.db.flush()

    async def check_short_code_exists(self, short_code: str) -> bool:
        """
        Check if a short code is already in use.

        Includes deleted URLs to prevent short code reuse.
        """
        result = await self.db.execute(
            select(func.count(URL.id)).where(URL.short_code == short_code)
        )
        return result.scalar_one() > 0
