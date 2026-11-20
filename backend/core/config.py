"""Application configuration and environment settings.

Handles configuration loading using Pydantic Settings with strict validation.
Ensures that production configurations never silently fall back to SQLite.
"""

from typing import List, Literal, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings class loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file="backend/.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General App settings
    APP_NAME: str = "Kopeyka AI API"
    ENVIRONMENT: Literal["development", "testing", "production"] = "development"
    DEBUG: bool = False
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # CORS settings
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Database connection parameters
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = "password"
    DB_NAME: str = "kopeyka_db"

    # Explicit Database URL override
    DATABASE_URL: Optional[str] = None

    # SQLite fallback control: MUST be explicitly opted-in and is FORBIDDEN in production.
    USE_SQLITE_FALLBACK: bool = Field(
        default=False,
        description="Explicitly allow SQLite fallback for offline development/testing.",
    )
    SQLITE_URL: str = "sqlite:///./kopeyka.db"

    @field_validator("USE_SQLITE_FALLBACK")
    @classmethod
    def validate_sqlite_fallback(cls, v: bool, info) -> bool:
        env = info.data.get("ENVIRONMENT", "development")
        if v and env == "production":
            raise ValueError(
                "CRITICAL: USE_SQLITE_FALLBACK cannot be enabled in a production environment! "
                "Production requires a dedicated MySQL instance."
            )
        return v

    def get_database_url(self) -> str:
        """Constructs or returns the effective database URL based on environment rules."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


settings = Settings()
