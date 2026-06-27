"""URL ORM model."""

import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base, TimestampMixin


class URL(Base, TimestampMixin):
    """
    Represents a shortened URL mapping.

    Stores the short_code → original_url mapping along with metadata
    like ownership, click count, expiration, and soft-delete state.
    """

    __tablename__ = "urls"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    short_code = Column(String(30), unique=True, nullable=False, index=True)
    original_url = Column(Text, nullable=False)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    is_custom_alias = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    click_count = Column(BigInteger, default=0, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # [TRACE: ADDED] Added group_id foreign key to group URLs into collection folders in Phase 2.
    group_id = Column(UUID(as_uuid=True), ForeignKey("groups.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    user = relationship("User", back_populates="urls")
    group = relationship("Group", back_populates="urls")

    # Composite and partial indexes for query performance
    __table_args__ = (
        Index("ix_urls_user_id", "user_id"),
        Index("ix_urls_original_url_user_id", "original_url", "user_id"),
        Index(
            "ix_urls_expires_at_active",
            "expires_at",
            postgresql_where=(is_active.is_(True)),
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<URL(short_code={self.short_code}, "
            f"url={self.original_url[:50]})>"
        )
