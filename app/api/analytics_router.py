# [TRACE: ADDED] Created Analytics Router to expose aggregated click trends and geolocations from MongoDB.
"""
Analytics API endpoints.

GET /api/urls/{short_code}/analytics — Expose aggregated traffic and metrics (owner only)
"""

from fastapi import APIRouter, Depends

from app.api.deps import get_cache_manager, get_click_repo, get_current_user, get_url_service
from app.core.redis import CacheManager
from app.repositories.click_repository import ClickRepository
from app.services.url_service import URLService

router = APIRouter(prefix="/api", tags=["Analytics"])


@router.get(
    "/urls/{short_code}/analytics",
    summary="Get URL click analytics",
    description="Retrieve click counts, daily trends, top referrers, device breakdown, and geo distribution (owner only).",
)
async def get_url_analytics(
    short_code: str,
    current_user: dict = Depends(get_current_user),
    url_service: URLService = Depends(get_url_service),
    click_repo: ClickRepository = Depends(get_click_repo),
    cache: CacheManager = Depends(get_cache_manager),
) -> dict:
    """Retrieve compiled traffic metrics for a specific short URL (owner only)."""
    # 1. Perform authorization verification (throws 404 if missing, 403 if unauthorized)
    await url_service.get_url_info(short_code, current_user["id"])

    # [TRACE: EDITED] Implemented cache-aside for analytics requests to avoid high-volume Mongo aggregations.
    # 2. Check cache first
    cached_analytics = await cache.get_analytics_cache(short_code)
    if cached_analytics:
        return cached_analytics

    # 3. Query aggregated results from NoSQL MongoDB Click logs on cache miss
    analytics_payload = await click_repo.get_aggregate_analytics(short_code)

    # 4. Store in cache (expires in 5 minutes / 300 seconds)
    await cache.set_analytics_cache(short_code, analytics_payload, ttl_seconds=300)

    return analytics_payload
