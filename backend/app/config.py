"""Application configuration.

All runtime config comes from environment variables (loaded from `.env` in dev).
Keeping this in one typed Settings object means the rest of the app never reads
os.environ directly — it asks `settings` and gets validated, typed values.
"""

from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"
    APP_NAME: str = "Nutrition App API"

    JWT_SECRET: str = "change-me-in-production"
    JWT_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Optional: only required for M3 plan generation.
    ANTHROPIC_API_KEY: Optional[str] = None

    # Comma-separated list of allowed frontend origins (no spaces).
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def async_database_url(self) -> str:
        """Normalize provider-supplied Postgres URLs to the asyncpg driver scheme.

        Render (and most hosts) hand out `postgres://` or `postgresql://` URLs,
        but SQLAlchemy's async engine needs the `+asyncpg` driver suffix.
        """
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://"):]
        return url


settings = Settings()
