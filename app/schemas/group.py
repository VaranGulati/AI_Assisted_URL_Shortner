# [TRACE: ADDED] Created Pydantic schema validation structures for groups and url group associations.
"""Group request/response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CreateGroupRequest(BaseModel):
    """Payload to create a new link collection group."""

    name: str = Field(..., min_length=1, max_length=100, description="Name of the group")


class GroupResponse(BaseModel):
    """Standard representation of a Group."""

    id: UUID
    name: str
    user_id: UUID
    created_at: datetime

    model_config = {"from_attributes": True}


class AssignGroupRequest(BaseModel):
    """Payload to assign a URL to a group."""

    group_id: UUID | None = Field(None, description="The ID of the group, or null to remove association")
