"""Application configuration and environment settings.

Handles configuration loading using Pydantic Settings with strict validation.
Ensures that production configurations never silently fall back to SQLite.
"""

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

    # LLM Assistant Settings
    LLM_PROVIDER: Literal["gemini", "openai", "groq", "custom"] = "gemini"
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL: str = "gemini-1.5-flash"
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_TOKENS: int = 1000
    LLM_TEMPERATURE: float = 0.2
    LLM_BASE_URL: Optional[str] = None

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
            return self.DATABASE_URL
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


settings = Settings()
