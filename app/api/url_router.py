"""
URL management API endpoints.

POST   /api/shorten             — Create a short URL
GET    /api/urls/{short_code}   — Get URL metadata
GET    /api/urls                — List user's URLs (paginated)
DELETE /api/urls/{short_code}   — Soft-delete a short URL
"""

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_url_service
from app.api.rate_limiter import shorten_rate_limit
from app.schemas.url import CreateURLRequest, URLListResponse, URLResponse
from app.services.url_service import URLService

router = APIRouter(prefix="/api", tags=["URLs"])


@router.post(
    "/shorten",
    response_model=URLResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a short URL",
    description="Shorten a long URL. Optionally provide a custom alias "
    "and/or expiration time in hours. If the same URL is submitted "
    "again, the existing short URL is returned (idempotent).",
    dependencies=[Depends(shorten_rate_limit)],
)
async def create_short_url(
    request: CreateURLRequest,
    current_user: dict = Depends(get_current_user),
    url_service: URLService = Depends(get_url_service),
) -> URLResponse:
    """Create a new short URL or return existing one for duplicates."""
    return await url_service.create_short_url(
        original_url=request.url,
        user_id=current_user["id"],
        custom_alias=request.custom_alias,
        expires_in_hours=request.expires_in_hours,
    )


@router.get(
    "/urls/{short_code}",
    response_model=URLResponse,
    summary="Get URL metadata",
    description="Retrieve metadata for a specific short URL "
    "including click count, creation date, and expiration.",
)
async def get_url_info(
    short_code: str,
    current_user: dict = Depends(get_current_user),
    url_service: URLService = Depends(get_url_service),
) -> URLResponse:
    """Get metadata for a short URL (owner only)."""
    return await url_service.get_url_info(
        short_code, current_user["id"]
    )


@router.get(
    "/urls",
    response_model=URLListResponse,
    summary="List user's URLs",
    description="Paginated list of all URLs created by the "
    "authenticated user, sorted by creation date (newest first).",
)
async def list_urls(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(
        20, ge=1, le=100, description="Items per page"
    ),
    current_user: dict = Depends(get_current_user),
    url_service: URLService = Depends(get_url_service),
) -> URLListResponse:
    """List all URLs for the authenticated user with pagination."""
    return await url_service.list_user_urls(
        user_id=current_user["id"],
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/urls/{short_code}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a short URL",
    description="Soft-delete a short URL. The short code is preserved "
    "to prevent reuse. Only the owner can delete.",
)
async def delete_url(
    short_code: str,
    current_user: dict = Depends(get_current_user),
    url_service: URLService = Depends(get_url_service),
) -> None:
    """Soft-delete a short URL (owner only)."""
    await url_service.delete_url(short_code, current_user["id"])
