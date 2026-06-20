"""MongoDB connection management using Motor (async driver).

The client is created on application startup and shared across requests.
Route handlers obtain the database via the ``get_database`` dependency.
"""

import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class _MongoState:
    """Holds the singleton client/database references."""

    client: AsyncIOMotorClient | None = None
    database: AsyncIOMotorDatabase | None = None


_state = _MongoState()


async def connect_to_mongo() -> None:
    """Open the MongoDB connection. Called on startup."""
    settings = get_settings()
    _state.client = AsyncIOMotorClient(settings.mongo_uri)
    _state.database = _state.client[settings.mongo_initdb_database]

    try:
        await _state.client.admin.command("ping")
        logger.info("Successfully connected to MongoDB.")

        await _state.database["clusters"].create_index("cluster_id", unique=True)
        await _state.database["search_indexes"].create_index("index_id", unique=True)
        await _state.database["forecasts"].create_index([("created_at", -1)])
        await _state.database["benchmark_results"].create_index([("stored_at", -1)])
        await _state.database["reports"].create_index([("created_at", -1)])
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB: {e}")
        raise


async def close_mongo_connection() -> None:
    """Close the MongoDB connection. Called on shutdown."""
    if _state.client is not None:
        _state.client.close()
        _state.client = None
        _state.database = None


def get_database() -> AsyncIOMotorDatabase:
    """FastAPI dependency returning the active database handle."""
    if _state.database is None:
        raise RuntimeError("MongoDB connection has not been initialised.")
    return _state.database
