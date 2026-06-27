# [TRACE: ADDED] Created Group Router to implement CRUD endpoints for URL collection groups in Phase 2.
"""
Group management API endpoints.

POST   /api/groups                     — Create a group
GET    /api/groups                     — List user's groups
POST   /api/urls/{short_code}/group    — Assign a URL to a group
GET    /api/groups/{group_id}/urls     — Get URLs in a group (paginated)
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_group_service
from app.schemas.group import AssignGroupRequest, CreateGroupRequest, GroupResponse
from app.schemas.url import URLListResponse
from app.services.group_service import GroupService

router = APIRouter(prefix="/api", tags=["Link Groups"])


@router.post(
    "/groups",
    response_model=GroupResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a link group",
    description="Create a new collection folder to organize short URLs.",
)
async def create_group(
    request: CreateGroupRequest,
    current_user: dict = Depends(get_current_user),
    group_service: GroupService = Depends(get_group_service),
) -> GroupResponse:
    """Create a new group for the authenticated user."""
    return await group_service.create_group(request.name, current_user["id"])


@router.get(
    "/groups",
    response_model=list[GroupResponse],
    summary="List link groups",
    description="Retrieve all groups created by the authenticated user.",
)
async def list_groups(
    current_user: dict = Depends(get_current_user),
    group_service: GroupService = Depends(get_group_service),
) -> list[GroupResponse]:
    """List all groups owned by the authenticated user."""
    return await group_service.list_groups(current_user["id"])


@router.post(
    "/urls/{short_code}/group",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Assign URL to a group",
    description="Associate a short URL with a group, or set group_id to null to remove it.",
)
async def assign_url_to_group(
    short_code: str,
    request: AssignGroupRequest,
    current_user: dict = Depends(get_current_user),
    group_service: GroupService = Depends(get_group_service),
) -> None:
    """Assign a short URL to a group (owner only)."""
    await group_service.assign_url_to_group(
        short_code=short_code,
        group_id=request.group_id,
        user_id=current_user["id"],
    )


@router.get(
    "/groups/{group_id}/urls",
    response_model=URLListResponse,
    summary="Get URLs in a group",
    description="Get paginated list of active shortened URLs contained in a group.",
)
async def get_urls_in_group(
    group_id: UUID,
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_user: dict = Depends(get_current_user),
    group_service: GroupService = Depends(get_group_service),
) -> URLListResponse:
    """List shortened URLs belonging to a group with pagination (owner only)."""
    return await group_service.get_urls_in_group(
        group_id=group_id,
        user_id=current_user["id"],
        page=page,
        page_size=page_size,
    )
