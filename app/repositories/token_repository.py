"""Data access layer for RefreshToken entities."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.token import RefreshToken


class TokenRepository:
    """
    Repository for refresh token CRUD operations.

    Manages the lifecycle of refresh tokens: creation, validation,
    individual revocation, and bulk revocation per user.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_id: UUID, token_hash: str) -> RefreshToken:
        """
        Store a new refresh token hash.

        The token's expiration is calculated from the configured
        REFRESH_TOKEN_EXPIRE_DAYS setting.
        """
        settings = get_settings()
        token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.db.add(token)
        await self.db.flush()
        return token

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """
        Find a valid (non-revoked, non-expired) refresh token by its hash.

        Returns None if the token is revoked, expired, or doesn't exist.
        """
        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.is_revoked.is_(False),
                RefreshToken.expires_at > datetime.now(UTC),
            )
        )
        return result.scalar_one_or_none()

    async def revoke(self, token: RefreshToken) -> None:
        """Revoke a specific refresh token (used during token rotation)."""
        token.is_revoked = True
        await self.db.flush()

    async def revoke_all_for_user(self, user_id: UUID) -> int:
        """
        Revoke all active refresh tokens for a user.

        Used for security events like password changes or forced logout.

        Returns:
            Number of tokens revoked.
        """
        result = await self.db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked.is_(False),
            )
            .values(is_revoked=True)
        )
        await self.db.flush()
        return result.rowcount
