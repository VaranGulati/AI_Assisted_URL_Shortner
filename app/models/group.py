# [TRACE: ADDED] Created Group ORM model to support link groups collections for users.
"""Group ORM model."""

import uuid

from sqlalchemy import Column, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base, TimestampMixin


class Group(Base, TimestampMixin):
    """
    Represents a collection group created by a user to organize short URLs.
    """

    __tablename__ = "groups"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # Relationships
    urls = relationship("URL", back_populates="group")

    __table_args__ = (
        Index("ix_groups_user_id", "user_id"),
        Index("ix_groups_user_id_name", "user_id", "name", unique=True),
    )

    def __repr__(self) -> str:
        return f"<Group(id={self.id}, name={self.name})>"
