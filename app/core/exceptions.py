"""
Custom exception hierarchy for the URL Shortener service.

All exceptions extend AppException with structured error codes,
HTTP status codes, and optional detail payloads. These are caught
by the global exception handler in middleware.py and converted to
standardized JSON error responses.
"""

from typing import Any


class AppException(Exception):  # noqa: N818
    """Base exception for all application errors."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ):
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        super().__init__(message)


# ── 400 Bad Request ──────────────────────────────────


class InvalidURLError(AppException):
    """Raised when a submitted URL fails validation."""

    def __init__(
        self,
        message: str = "The provided URL is invalid.",
        details: dict | None = None,
    ):
        super().__init__(400, "INVALID_URL", message, details)


class InvalidAliasError(AppException):
    """Raised when a custom alias fails validation rules."""

    def __init__(
        self,
        message: str = "The custom alias is invalid.",
        details: dict | None = None,
    ):
        super().__init__(400, "INVALID_ALIAS", message, details)


# ── 401 Unauthorized ────────────────────────────────


class UnauthorizedError(AppException):
    """Raised when authentication is required but missing or invalid."""

    def __init__(self, message: str = "Authentication required."):
        super().__init__(401, "UNAUTHORIZED", message)


class TokenExpiredError(AppException):
    """Raised when a JWT token has expired."""

    def __init__(self, message: str = "Token has expired."):
        super().__init__(401, "TOKEN_EXPIRED", message)


# ── 403 Forbidden ───────────────────────────────────


class ForbiddenError(AppException):
    """Raised when a user lacks permission for the requested resource."""

    def __init__(
        self,
        message: str = "You do not have permission to access this resource.",
    ):
        super().__init__(403, "FORBIDDEN", message)


# ── 404 Not Found ───────────────────────────────────


class URLNotFoundError(AppException):
    """Raised when a short code doesn't map to any URL."""

    def __init__(self, short_code: str):
        super().__init__(
            404, "URL_NOT_FOUND", f"Short URL '{short_code}' not found."
        )


# ── 409 Conflict ────────────────────────────────────


class AliasTakenError(AppException):
    """Raised when a custom alias is already in use."""

    def __init__(self, alias: str):
        super().__init__(
            409, "ALIAS_TAKEN", f"The alias '{alias}' is already in use."
        )


class EmailTakenError(AppException):
    """Raised when a registration attempt uses an existing email."""

    def __init__(self):
        super().__init__(
            409, "EMAIL_TAKEN", "An account with this email already exists."
        )


# ── 410 Gone ────────────────────────────────────────


class URLExpiredError(AppException):
    """Raised when a short URL has passed its expiration time."""

    def __init__(self, short_code: str):
        super().__init__(
            410, "URL_EXPIRED", f"Short URL '{short_code}' has expired."
        )


# ── 429 Too Many Requests ───────────────────────────


class RateLimitError(AppException):
    """Raised when a client exceeds the rate limit for an endpoint."""

    def __init__(self, retry_after: int = 60):
        super().__init__(
            429,
            "RATE_LIMITED",
            "Rate limit exceeded. Please try again later.",
            details={"retry_after_seconds": retry_after},
        )
