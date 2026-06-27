# [TRACE: ADDED] Created MongoDB click logs schema representation for structured document serialization.
"""
Pydantic schemas and metadata representing click documents stored in MongoDB.
"""

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class ClickLog(BaseModel):
    """
    Represents a single click redirect log document in MongoDB.

    Captures context of the redirection for analytics processing.
    """

    short_code: str = Field(..., index=True)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ip_hash: str = Field(..., description="Anonymized hash of client IP address")
    referrer: str | None = Field(None, description="HTTP Referer header value")
    user_agent: str | None = Field(None, description="HTTP User-Agent header value")
    country: str = Field("Unknown", description="Resolved geographic country code")
    device_platform: str = Field("Unknown", description="Derived device category (Desktop/Mobile/Tablet)")
    browser: str = Field("Unknown", description="Derived browser name")

    model_config = {
        "json_schema_extra": {
            "example": {
                "short_code": "wiki",
                "timestamp": "2026-06-27T12:00:00Z",
                "ip_hash": "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
                "referrer": "https://t.co/",
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)...",
                "country": "US",
                "device_platform": "Desktop",
                "browser": "Chrome",
            }
        }
    }
