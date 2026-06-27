# [TRACE: ADDED] Created GroupRepository class to implement data access queries for link group collections.
"""Data access layer for Group entities."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.group import Group
from app.models.url import URL


class GroupRepository:
    """
    Repository for Group CRUD and group-to-URL assignment operations.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, name: str, user_id: UUID) -> Group:
        """Create a new URL collection group."""
        group = Group(name=name, user_id=user_id)
        self.db.add(group)
        await self.db.flush()
        return group

    async def get_by_id(self, group_id: UUID, user_id: UUID) -> Group | None:
        """Get a group by ID verifying user ownership."""
        result = await self.db.execute(
            select(Group).where(Group.id == group_id, Group.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: UUID) -> list[Group]:
        """List all groups created by a user."""
        result = await self.db.execute(
            select(Group).where(Group.user_id == user_id).order_by(Group.name.asc())
        )
        return list(result.scalars().all())

    async def assign_url_to_group(self, url: URL, group_id: UUID | None) -> None:
        """Associate a URL mapping with a group (or remove from group if group_id is None)."""
        url.group_id = group_id
        await self.db.flush()

    async def get_urls_in_group(
        self, group_id: UUID, offset: int, limit: int
    ) -> tuple[list[URL], int]:
        """
        Get a paginated list of URLs inside a group, along with the total count.
        """
        # Count query
        count_result = await self.db.execute(
            select(func.count(URL.id)).where(
                URL.group_id == group_id,
                URL.is_active.is_(True),
            )
        )
        total = count_result.scalar_one()

        # Data query
        result = await self.db.execute(
            select(URL)
            .where(URL.group_id == group_id, URL.is_active.is_(True))
            .order_by(URL.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        urls = list(result.scalars().all())
        return urls, total
