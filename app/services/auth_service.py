"""
Authentication service.

Business logic for user registration, login (JWT issuance),
and token refresh with rotation.
"""

import logging

from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.core.exceptions import EmailTakenError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.repositories.token_repository import TokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse

logger = logging.getLogger(__name__)


class AuthService:
    """
    Handles authentication business logic.

    Flows:
    - Register: validate → hash password → persist user
    - Login: validate credentials → issue JWT access + refresh tokens
    - Refresh: validate refresh token → rotate → issue new pair
    """

    def __init__(
        self,
        user_repo: UserRepository,
        token_repo: TokenRepository,
    ):
        self.user_repo = user_repo
        self.token_repo = token_repo
        self.settings = get_settings()

    async def register(self, email: str, password: str) -> dict:
        """
        Register a new user.

        Args:
            email: User's email address (must be unique).
            password: Plaintext password (will be hashed).

        Returns:
            Dict with user id, email, and created_at.

        Raises:
            EmailTakenError: If email is already registered.
        """
        password_hashed = hash_password(password)
        try:
            user = await self.user_repo.create(
                email=email, password_hash=password_hashed
            )
        except IntegrityError:
            raise EmailTakenError()

        logger.info(f"User registered: {email}")
        return {
            "id": user.id,
            "email": user.email,
            "is_active": user.is_active,
            "created_at": user.created_at,
        }

    async def login(self, email: str, password: str) -> TokenResponse:
        """
        Authenticate user and return JWT token pair.

        Args:
            email: User's email address.
            password: Plaintext password.

        Returns:
            TokenResponse with access_token, refresh_token, and metadata.

        Raises:
            UnauthorizedError: If credentials are invalid.
        """
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")

        # Generate token pair
        access_token = create_access_token(user.id, user.email)
        raw_refresh, refresh_hash = create_refresh_token(user.id)

        # Persist refresh token hash in DB
        await self.token_repo.create(
            user_id=user.id, token_hash=refresh_hash
        )

        logger.info(f"User logged in: {email}")
        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def refresh_tokens(
        self, raw_refresh_token: str
    ) -> TokenResponse:
        """
        Rotate tokens: validate old refresh token, issue new pair,
        revoke old refresh token.

        This implements refresh token rotation — the old refresh token
        is invalidated on use, preventing replay attacks.

        Args:
            raw_refresh_token: The raw refresh token from the client.

        Returns:
            New TokenResponse with rotated tokens.

        Raises:
            UnauthorizedError: If refresh token is invalid or expired.
        """
        token_hash = hash_refresh_token(raw_refresh_token)
        token_record = await self.token_repo.get_by_hash(token_hash)

        if not token_record:
            raise UnauthorizedError("Invalid or expired refresh token.")

        # Fetch user
        user = await self.user_repo.get_by_id(token_record.user_id)
        if not user:
            raise UnauthorizedError("User not found.")

        # Revoke old refresh token (rotation)
        await self.token_repo.revoke(token_record)

        # Issue new token pair
        access_token = create_access_token(user.id, user.email)
        raw_new_refresh, new_refresh_hash = create_refresh_token(user.id)

        await self.token_repo.create(
            user_id=user.id, token_hash=new_refresh_hash
        )

        logger.info(f"Tokens refreshed for user: {user.email}")
        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_new_refresh,
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
