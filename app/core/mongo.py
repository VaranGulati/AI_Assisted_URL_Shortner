# [TRACE: ADDED] Created MongoDB connection lifecycle management module for Phase 2 separated stores architecture.
"""
MongoDB connection setup using Motor (async driver).

Provides functions to initialize, close, and get the database client
and database instances for logging click events.
"""

from motor.motor_asyncio import AsyncIOMotorClient

from app.config import get_settings

# Module-level client, initialized in main lifespan hook
mongo_client: AsyncIOMotorClient | None = None


async def init_mongo() -> None:
    """Initialize the async MongoDB client connection pool."""
    global mongo_client
    settings = get_settings()
    # Connect using configured MONGO_URL
    mongo_client = AsyncIOMotorClient(settings.MONGO_URL)


async def close_mongo() -> None:
    """Close the MongoDB connection pool."""
    global mongo_client
    if mongo_client:
        mongo_client.close()


def get_mongo_db():
    """Retrieve the default database instance for the application."""
    global mongo_client
    if mongo_client is None:
        raise RuntimeError("MongoDB client is not initialized. Run init_mongo() first.")
    settings = get_settings()
    return mongo_client[settings.MONGO_DB_NAME]
