# [TRACE: ADDED] Created GroupService to implement Group collection orchestration and user authorization rules.
"""
Link groups collection business service.
"""

from uuid import UUID

from app.config import get_settings
from app.core.exceptions import ForbiddenError, URLNotFoundError
from app.repositories.group_repository import GroupRepository
from app.repositories.url_repository import URLRepository
from app.schemas.group import GroupResponse
from app.schemas.url import URLListResponse, URLResponse


class GroupService:
    """
    Business service coordinating groups and URL collection mappings.
    """

    def __init__(self, group_repo: GroupRepository, url_repo: URLRepository):
        self.group_repo = group_repo
        self.url_repo = url_repo
        self.settings = get_settings()

    async def create_group(self, name: str, user_id: UUID) -> GroupResponse:
        """Create a new group."""
        group = await self.group_repo.create(name, user_id)
        return GroupResponse.model_validate(group)

    async def list_groups(self, user_id: UUID) -> list[GroupResponse]:
        """List all groups owned by a user."""
        groups = await self.group_repo.list_by_user(user_id)
        return [GroupResponse.model_validate(g) for g in groups]

    async def assign_url_to_group(
        self, short_code: str, group_id: UUID | None, user_id: UUID
    ) -> None:
        """
        Assign a short URL to a group.

        Verifies that:
        - The URL exists and is owned by the user.
        - The Group exists and is owned by the user (if group_id is provided).
        """
        # 1. Verify URL ownership
        url = await self.url_repo.get_by_short_code(short_code)
        if not url:
            raise URLNotFoundError(short_code)
        if url.user_id != user_id:
            raise ForbiddenError()

        # 2. Verify Group ownership if associating
        if group_id is not None:
            group = await self.group_repo.get_by_id(group_id, user_id)
            if not group:
                # Group doesn't exist or doesn't belong to the user
                raise ForbiddenError("Group not found or access denied.")

        # 3. Perform assignment
        await self.group_repo.assign_url_to_group(url, group_id)

    async def get_urls_in_group(
        self, group_id: UUID, user_id: UUID, page: int, page_size: int
    ) -> URLListResponse:
        """
        Get a paginated list of URLs inside a group.
        Verifies that the group is owned by the requesting user.
        """
        # 1. Verify Group ownership
        group = await self.group_repo.get_by_id(group_id, user_id)
        if not group:
            raise ForbiddenError("Group not found or access denied.")

        # 2. Query paginated urls
        offset = (page - 1) * page_size
        urls, total = await self.group_repo.get_urls_in_group(group_id, offset, page_size)

        total_pages = (total + page_size - 1) // page_size

        return URLListResponse(
            items=[self._to_response(u) for u in urls],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def _to_response(self, url) -> URLResponse:
        """Convert ORM URL model to URLResponse schema."""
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
