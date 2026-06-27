"""URL request/response schemas."""

import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class CreateURLRequest(BaseModel):
    """Request to create a short URL with optional custom alias and TTL."""

    url: str = Field(..., description="The original long URL to shorten")
    custom_alias: str | None = Field(
        None, description="Optional custom short code"
    )
    expires_in_hours: int | None = Field(
        None,
        ge=1,
        le=8760,  # max 1 year
        description="Optional TTL in hours",
    )

    @field_validator("url")
    @classmethod
    def validate_url_format(cls, v: str) -> str:
        """Strip whitespace from input URL."""
        return v.strip()

    @field_validator("custom_alias")
    @classmethod
    def validate_custom_alias(cls, v: str | None) -> str | None:
        """Validate custom alias format and check against reserved words."""
        if v is None:
            return v
        v = v.strip().lower()
        if not re.match(r"^[a-z0-9][a-z0-9\-_]{1,28}[a-z0-9]$", v):
            raise ValueError(
                "Alias must be 3-30 chars: alphanumeric, hyphens, "
                "underscores. Must start and end with alphanumeric."
            )
        reserved = {
            "api", "health", "admin", "static", "docs", "redoc",
            "openapi", "favicon",
        }
        if v in reserved:
            raise ValueError(
                f"'{v}' is a reserved word and cannot be used as an alias."
            )
        return v


class URLResponse(BaseModel):
    """Response model for a single short URL with metadata."""

    id: UUID
    short_code: str
    short_url: str  # Full URL: {base_url}/{short_code}
    original_url: str
    is_custom_alias: bool
    is_active: bool
    click_count: int
    expires_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class URLListResponse(BaseModel):
    """Paginated list of URLs."""

    items: list[URLResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
