"""
FastAPI application entry point.

Initializes database, Redis client, configures middleware,
handles global exceptions, and wires up the API routers.
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

# [TRACE: ADDED] Import Phase 2 routers (analytics, qr, groups).
from app.api import (
    analytics_router,
    auth_router,
    group_router,
    health_router,
    qr_router,
    redirect_router,
    url_router,
)
from app.config import get_settings
from app.core.database import close_db, init_db
from app.core.exceptions import AppException
from app.core.middleware import (
    CorrelationIdMiddleware,
    app_exception_handler,
    generic_exception_handler,
)

# [TRACE: ADDED] Import Mongo initialization and cleanup lifecycle hooks.
from app.core.mongo import close_mongo, init_mongo
from app.core.redis import close_redis, init_redis

# Configure basic structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage lifecycle events for database and cache connections."""
    # Startup: Initialize DB, Redis, and MongoDB connection pools
    await init_db()
    await init_redis()
    # [TRACE: ADDED] Initialize MongoDB async connection pool.
    await init_mongo()
    logging.info("Application lifespan started.")
    yield
    # Shutdown: Close database, Redis, and MongoDB pools gracefully
    # [TRACE: ADDED] Close MongoDB connection pool.
    await close_mongo()
    await close_redis()
    await close_db()
    logging.info("Application lifespan stopped.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="A production-grade URL shortener service with JWT auth, "
        "caching, and analytics.",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # Register middleware
    app.add_middleware(CorrelationIdMiddleware)

    # Register exception handlers
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

    # Include routers.
    # Note: Specific paths are placed before the catch-all redirect route.
    app.include_router(health_router.router)
    app.include_router(auth_router.router)
    app.include_router(url_router.router)
    # [TRACE: ADDED] Added Phase 2 routers (analytics, qr, groups) before catch-all redirect.
    app.include_router(analytics_router.router)
    app.include_router(qr_router.router)
    app.include_router(group_router.router)
    app.include_router(redirect_router.router)  # Handles /{short_code}

    return app


app = create_app()
