"""
Centralized application configuration.

All settings are loaded from environment variables with sensible defaults.
Uses Pydantic BaseSettings for type-safe, validated configuration.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # ── App ──────────────────────────────────────────────
    APP_NAME: str = "URL Shortener"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    BASE_URL: str = "http://localhost:8000"

    # ── PostgreSQL ───────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://urlshortener:urlshortener@localhost:5432/urlshortener"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_ECHO: bool = False

    # ── Redis ────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_URL_CACHE_TTL: int = 3600
    REDIS_POOL_SIZE: int = 10

    # [TRACE: ADDED] MongoDB settings configuration for separated stores architecture in Phase 2.
    MONGO_URL: str = "mongodb://localhost:27017"
    MONGO_DB_NAME: str = "urlshortener_analytics"

    # ── JWT Auth ─────────────────────────────────────────
    JWT_SECRET_KEY: str = "CHANGE-ME-IN-PRODUCTION"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Password Hashing ────────────────────────────────
    BCRYPT_ROUNDS: int = 12

    # ── URL Shortening ───────────────────────────────────
    SHORT_CODE_LENGTH: int = 7
    MAX_CUSTOM_ALIAS_LENGTH: int = 30
    MIN_CUSTOM_ALIAS_LENGTH: int = 3
    ALLOWED_SCHEMES: list[str] = ["http", "https"]
    VALIDATE_URL_REACHABILITY: bool = False
    URL_REACHABILITY_TIMEOUT: int = 5
    SHORTCODE_HMAC_SECRET: str = "CHANGE-ME-SHORTCODE-SECRET"

    # ── Rate Limiting ────────────────────────────────────
    RATE_LIMIT_SHORTEN: int = 100
    RATE_LIMIT_REDIRECT: int = 500
    RATE_LIMIT_AUTH: int = 10
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache
def get_settings() -> Settings:
    """Singleton settings instance, cached for application lifetime."""
    return Settings()
