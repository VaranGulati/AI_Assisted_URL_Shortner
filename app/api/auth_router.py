"""
Authentication API endpoints.

POST /api/auth/register — Create a new user account
POST /api/auth/login    — Authenticate and receive JWT tokens
POST /api/auth/refresh  — Refresh an access token using a refresh token
"""

from fastapi import APIRouter, Depends, status

from app.api.deps import get_auth_service
from app.api.rate_limiter import auth_rate_limit
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Create a new user account with email and password. "
    "Password must be 8+ characters with uppercase, lowercase, "
    "digit, and special character.",
    dependencies=[Depends(auth_rate_limit)],
)
async def register(
    request: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    """Register a new user and return their profile."""
    return await auth_service.register(
        email=request.email, password=request.password
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and get JWT tokens",
    description="Authenticate with email/password and receive "
    "access + refresh tokens.",
    dependencies=[Depends(auth_rate_limit)],
)
async def login(
    request: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Authenticate user and return JWT token pair."""
    return await auth_service.login(
        email=request.email, password=request.password
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Exchange a valid refresh token for a new access + "
    "refresh token pair. The old refresh token is invalidated.",
    dependencies=[Depends(auth_rate_limit)],
)
async def refresh(
    request: RefreshRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Rotate tokens: old refresh token → new access + refresh pair."""
    return await auth_service.refresh_tokens(
        raw_refresh_token=request.refresh_token
    )
