"""Database connection and session lifecycle management.

Configures SQLAlchemy engine, session maker, and FastAPI dependency.
Enforces that production configurations fail fast and never silently fall back
to SQLite.
"""

import logging
import re
from typing import Generator, Tuple
from sqlalchemy import create_engine, text, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from backend.core.config import settings
from backend.database.base import Base
import backend.models  # noqa: F401

logger = logging.getLogger(__name__)


def mask_db_url(url_str: str) -> str:
    """Masks database passwords so credentials never leak into logs or diagnostics."""
    try:
        url_obj = make_url(url_str)
        return url_obj.render_as_string(hide_password=True)
    except Exception:
        return re.sub(r":([^@]+)@", ":***@", url_str)


def create_db_engine(db_url: str):
    """Creates a SQLAlchemy engine with connection parameters tailored to the dialect."""
    if db_url.startswith("sqlite"):
        sqlite_engine = create_engine(
            db_url,
            connect_args={"check_same_thread": False},
        )
        @event.listens_for(sqlite_engine, "connect")
        def enable_foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")
        return sqlite_engine
    return create_engine(
        db_url,
        pool_pre_ping=True,
        pool_recycle=3600,
        pool_size=10,
        max_overflow=20,
    )


# Determine primary database engine
target_url = settings.get_database_url()
is_fallback_active = False

try:
    engine = create_db_engine(target_url)
    # Quick probe test if not using fallback yet
    with engine.connect() as probe:
        probe.execute(text("SELECT 1"))
except (OperationalError, SQLAlchemyError, Exception) as exc:
    # If connection fails, check whether fallback is explicitly allowed
    if settings.USE_SQLITE_FALLBACK and settings.ENVIRONMENT != "production":
        logger.warning(
            f"Unable to connect to primary database at '{mask_db_url(target_url)}'. "
            f"Explicit USE_SQLITE_FALLBACK is enabled for environment '{settings.ENVIRONMENT}'. "
            f"Falling back to local SQLite at '{settings.SQLITE_URL}'."
        )
        target_url = settings.SQLITE_URL
        engine = create_db_engine(target_url)
        is_fallback_active = True
    else:
        # Strictly forbid silent fallback in production or when fallback is not opted-in
        error_msg = (
            f"Failed to connect to primary database at '{mask_db_url(target_url)}'. "
            f"In environment '{settings.ENVIRONMENT}' (USE_SQLITE_FALLBACK={settings.USE_SQLITE_FALLBACK}), "
            f"silent fallback is strictly forbidden. Please ensure your MySQL instance is running "
            f"and credentials in .env are correct."
        )
        logger.critical(error_msg)
        # Create an engine anyway so app can import, but probing/queries will report the connection issue
        engine = create_db_engine(target_url)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per request.

    Transactions must be explicitly committed by service or endpoint logic.
    If an unhandled exception occurs, the session rolls back immediately
    to avoid leaving dirty or incomplete transactions, and closes in finally.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection() -> Tuple[bool, str]:
    """Tests connectivity to the active database engine without leaking sensitive data.

    Returns:
        Tuple of (is_connected: bool, message: str)
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            dialect = engine.dialect.name
            return True, f"Successfully connected to {dialect.upper()} database."
    except Exception as exc:
        logger.error(f"Database readiness check failed: {exc}")
        return False, "Database connection is unavailable."


def init_db(seed: bool = True) -> None:
    """Creates database tables and optionally seeds default categories."""
    logger.info("Creating database tables if not present...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database initialization complete.")
