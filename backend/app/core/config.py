"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings.

    Values are read from environment variables (and an optional .env file).
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongo_uri: str = "mongodb://localhost:27017"
    mongo_initdb_database: str = "scalelens"
    # Redis connection URL (used for response caching).
    redis_url: str = "redis://localhost:6380"
    # Comma-separated list of allowed CORS origins.
    cors_origins: str = "http://localhost:5173"
    api_secret_key: str = "scalelens-secret-key"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
