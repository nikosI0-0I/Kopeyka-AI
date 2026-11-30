"""FastAPI application entrypoint for Kopeyka AI API."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Response, status, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from backend.core.config import settings
from backend.routers.auth import router as auth_router
from backend.routers.users import router as users_router
from backend.routers.calendar import router as calendar_router
from fastapi.middleware.cors import CORSMiddleware

from backend.database.connection import init_db, check_database_connection
from backend.routers.transactions import router as transactions_router
from backend.routers.categories import router as categories_router
from backend.routers.budgets import router as budgets_router
from backend.routers.analytics import router as analytics_router
from backend.routers.ai import router as ai_router
from backend.routers.imports import router as imports_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle hook: runs database table verification and seeding on startup."""
    try:
        if settings.ENVIRONMENT != "production":
            init_db(seed=False)
    except Exception as exc:
        logger.warning(f"Could not automatically initialize database on startup: {exc}")
    yield


app = FastAPI(
    title="KopeykaAIMulti-User",
    description="Backend REST API for Kopeyka AI Personal Finance Management",
    version="0.2.0",
    lifespan=lifespan,
)

# CORS middleware allowing requests from React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "This change conflicts with an existing record."})


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(calendar_router)

# Mount modular routers
app.include_router(transactions_router)
app.include_router(categories_router)
app.include_router(budgets_router)
app.include_router(analytics_router)
app.include_router(ai_router)
app.include_router(imports_router)


@app.get("/", tags=["Health"])
def home():
    """Health check / root endpoint."""
    return {
        "message": "Kopeyka AI API is running!",
        "version": "0.2.0",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
@app.get("/ready", tags=["Health"])
def readiness_check(response: Response):
    """Probes database readiness and reports service status."""
    is_connected, _ = check_database_connection()
    if is_connected:
        return {
            "status": "ready",
            "database": "connected",
            "version": "0.2.0",
        }
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "unhealthy",
        "database": "disconnected",
        "version": "0.2.0",
    }
