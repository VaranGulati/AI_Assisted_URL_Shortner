"""
Health check API endpoint.

GET /health — Returns service health including DB and Cache status.
"""

import time

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_cache_manager
from app.config import get_settings
from app.core.database import get_db
from app.core.redis import CacheManager
from app.schemas.common import HealthCheckResponse

router = APIRouter(tags=["Health"])

# Track app start time for uptime calculation
_start_time = time.monotonic()


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health check",
    description="Returns service health status including PostgreSQL and Redis connectivity.",
)
async def health_check(
    db: AsyncSession = Depends(get_db),
    cache: CacheManager = Depends(get_cache_manager),
) -> HealthCheckResponse:
    """Return health details of database and cache components."""
    settings = get_settings()
    checks = {}

    # PostgreSQL health check
    try:
        start = time.monotonic()
        await db.execute(text("SELECT 1"))
        pg_latency = round((time.monotonic() - start) * 1000, 2)
        checks["postgresql"] = {"status": "up", "latency_ms": pg_latency}
    except Exception:
        checks["postgresql"] = {"status": "down", "latency_ms": 0.0}

    # Redis health check
    redis_ok, redis_latency = await cache.health_check()
    checks["redis"] = {
        "status": "up" if redis_ok else "down",
        "latency_ms": redis_latency,
    }

    # Determine aggregate health status
    all_up = all(c["status"] == "up" for c in checks.values())
    any_up = any(c["status"] == "up" for c in checks.values())

    if all_up:
        status = "healthy"
    elif any_up:
        status = "degraded"
    else:
        status = "unhealthy"

    return HealthCheckResponse(
        status=status,
        uptime_seconds=round(time.monotonic() - _start_time, 2),
        version=settings.APP_VERSION,
        checks=checks,
    )
