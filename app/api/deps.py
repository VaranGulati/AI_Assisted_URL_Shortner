"""
Shared FastAPI dependencies.

Provides dependency injection for repositories, services, and
authentication via FastAPI's Depends() system.
"""

from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import TokenExpiredError, UnauthorizedError

# [TRACE: ADDED] Import Mongo database helper and NoSQL click logging repository.
from app.core.mongo import get_mongo_db
from app.core.redis import CacheManager, get_redis
from app.core.security import decode_access_token
from app.repositories.click_repository import ClickRepository

# [TRACE: ADDED] Import Group repositories and services for Phase 2 Link Groups feature.
from app.repositories.group_repository import GroupRepository
from app.repositories.token_repository import TokenRepository
from app.repositories.url_repository import URLRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.group_service import GroupService
from app.services.redirect_service import RedirectService
from app.services.shortcode_generator import ShortCodeGenerator
from app.services.url_service import URLService
from app.services.url_validator import URLValidator

# ── Repository Dependencies ─────────────────────────


def get_user_repo(
    db: AsyncSession = Depends(get_db),
) -> UserRepository:
    """Provide a UserRepository scoped to the current request."""
    return UserRepository(db)


def get_url_repo(
    db: AsyncSession = Depends(get_db),
) -> URLRepository:
    """Provide a URLRepository scoped to the current request."""
    return URLRepository(db)


def get_token_repo(
    db: AsyncSession = Depends(get_db),
) -> TokenRepository:
    """Provide a TokenRepository scoped to the current request."""
    return TokenRepository(db)


# [TRACE: ADDED] Dependency function for GroupRepository.
def get_group_repo(db: AsyncSession = Depends(get_db)) -> GroupRepository:
    return GroupRepository(db)


def get_cache_manager(
    redis: aioredis.Redis = Depends(get_redis),
) -> CacheManager:
    """Provide a CacheManager wrapping the Redis client."""
    return CacheManager(redis)


# [TRACE: ADDED] Click log repository dependency for MongoDB.
def get_click_repo(db=Depends(get_mongo_db)) -> ClickRepository:
    return ClickRepository(db)


# ── Service Dependencies ────────────────────────────


def get_auth_service(
    user_repo: UserRepository = Depends(get_user_repo),
    token_repo: TokenRepository = Depends(get_token_repo),
) -> AuthService:
    """Provide an AuthService with injected repositories."""
    return AuthService(user_repo, token_repo)


def get_url_service(
    url_repo: URLRepository = Depends(get_url_repo),
    cache: CacheManager = Depends(get_cache_manager),
    db: AsyncSession = Depends(get_db),
) -> URLService:
    """Provide a URLService with all dependencies injected."""
    return URLService(
        url_repo=url_repo,
        shortcode_gen=ShortCodeGenerator(),
        url_validator=URLValidator(),
        cache=cache,
        db=db,
    )


# [TRACE: EDITED] Injected get_click_repo into get_redirect_service to support MongoDB redirect logging.
def get_redirect_service(
    url_repo: URLRepository = Depends(get_url_repo),
    cache: CacheManager = Depends(get_cache_manager),
    click_repo: ClickRepository = Depends(get_click_repo),
) -> RedirectService:
    """Provide a RedirectService for the redirect hot path."""
    return RedirectService(url_repo, cache, click_repo)


# [TRACE: ADDED] Dependency function for GroupService in Phase 2.
def get_group_service(
    group_repo: GroupRepository = Depends(get_group_repo),
    url_repo: URLRepository = Depends(get_url_repo),
) -> GroupService:
    return GroupService(group_repo, url_repo)


# ── Auth Dependencies ───────────────────────────────

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    user_repo: UserRepository = Depends(get_user_repo),
) -> dict:
    """
    Extract and validate JWT from the Authorization header via HTTPBearer.

    This dependency is used on all protected endpoints.
    Extracts the Bearer token, decodes the JWT, and verifies
    the user exists and is active.

    Returns:
        Dict with user 'id' (UUID) and 'email' (str).

    Raises:
        UnauthorizedError: If no token or invalid token.
        TokenExpiredError: If token has expired.
    """
    if not credentials or not credentials.credentials:
        raise UnauthorizedError()

    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise TokenExpiredError()

    user_id = UUID(payload["sub"])
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise UnauthorizedError("User not found.")

    return {"id": user.id, "email": user.email}
