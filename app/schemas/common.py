"""Common schemas used across multiple endpoints."""

from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Structured error detail in API error responses."""

    code: str
    message: str
    details: dict[str, Any] = {}
    request_id: str


class ErrorResponse(BaseModel):
    """Standard wrapper for all API error responses."""

    error: ErrorDetail


class HealthCheckResponse(BaseModel):
    """Health check endpoint response."""

    class ComponentHealth(BaseModel):
        """Health status of an individual component (DB, cache, etc.)."""

        status: str  # "up" | "down"
        latency_ms: float

    status: str  # "healthy" | "degraded" | "unhealthy"
    uptime_seconds: float
    version: str
    checks: dict[str, ComponentHealth]
