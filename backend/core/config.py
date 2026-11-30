"""Application configuration and environment settings.

Handles configuration loading using Pydantic Settings with strict validation.
Ensures that production configurations never silently fall back to SQLite.
"""

import secrets
from sqlalchemy.engine import URL
from typing import List, Literal, Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings class loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file="backend/.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General App settings
    APP_NAME: str = "KopeykaAIMulti-User"
    JWT_SECRET: str = Field(default_factory=lambda: secrets.token_urlsafe(48), min_length=32)
    ACCESS_TOKEN_MINUTES: int = Field(default=15, ge=1, le=60)
    REFRESH_TOKEN_DAYS: int = Field(default=7, ge=1, le=30)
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

    # LLM Assistant Settings
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL: str = "gemini-2.5-flash-lite"
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_TOKENS: int = 1000
    LLM_TEMPERATURE: float = 0.2

    # CSV Import Limits
    MAX_CSV_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_CSV_IMPORT_ROWS: int = 5000

    # Dedicated Live MySQL Test Database URL
    TEST_DATABASE_URL: Optional[str] = None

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

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        """Strictly validates configuration for production deployments."""
        if self.ENVIRONMENT == "production":
            if "JWT_SECRET" not in self.model_fields_set or len(self.JWT_SECRET) < 32 or self.JWT_SECRET.startswith("replace-"):
                raise ValueError("Production requires an explicit JWT_SECRET of at least 32 characters.")
            if self.DATABASE_URL and self.DATABASE_URL.startswith("sqlite"):
                raise ValueError("SQLite is for development only.")
            if self.DEBUG:
                raise ValueError("CRITICAL: DEBUG must be False in a production environment!")
            if self.USE_SQLITE_FALLBACK:
                raise ValueError("CRITICAL: USE_SQLITE_FALLBACK cannot be enabled in production!")

            # Require strong database credentials
            weak_passwords = {"", "password", "root", "admin", "123456", "kopeyka"}
            if (not self.DATABASE_URL or "password" in self.DATABASE_URL) and self.DB_PASSWORD.lower() in weak_passwords:
                raise ValueError(
                    "CRITICAL: Insecure default database password detected for production environment! "
                    "Please configure a strong DB_PASSWORD or DATABASE_URL."
                )
        return self

    def get_database_url(self) -> str:
        """Constructs or returns the effective database URL based on environment rules."""
        if self.DATABASE_URL:
            # Hosted Postgres providers use a generic URL; explicitly select psycopg 3.
            for prefix in ("postgresql://", "postgres://"):
                if self.DATABASE_URL.startswith(prefix):
                    return "postgresql+psycopg://" + self.DATABASE_URL[len(prefix):]
            return self.DATABASE_URL
        if self.ENVIRONMENT != "production":
            return self.SQLITE_URL
        return URL.create("mysql+pymysql", username=self.DB_USER, password=self.DB_PASSWORD, host=self.DB_HOST, port=self.DB_PORT, database=self.DB_NAME).render_as_string(hide_password=False)


settings = Settings()
