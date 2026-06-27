"""Data access layer for User entities."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """
    Repository for User CRUD operations.

    All database interactions for the User model go through this class,
    keeping SQL logic isolated from the service layer.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, email: str, password_hash: str) -> User:
        """
        Insert a new user.

        Args:
            email: User's email address (unique).
            password_hash: Bcrypt-hashed password.

        Returns:
            The created User instance with populated id.

        Raises:
            sqlalchemy.exc.IntegrityError: If email already exists.
        """
        user = User(email=email, password_hash=password_hash)
        self.db.add(user)
        await self.db.flush()  # Populate id without committing
        return user

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Fetch an active user by primary key."""
        result = await self.db.execute(
            select(User).where(User.id == user_id, User.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        """Fetch an active user by email address (used for login)."""
        result = await self.db.execute(
            select(User).where(
                User.email == email, User.is_active.is_(True)
            )
        )
        return result.scalar_one_or_none()
