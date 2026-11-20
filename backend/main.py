"""FastAPI application entrypoint for Kopeyka AI API."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database.connection import init_db
from backend.routers.transactions import router as transactions_router
from backend.routers.categories import router as categories_router
from backend.routers.budgets import router as budgets_router
from backend.routers.analytics import router as analytics_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle hook: runs database table verification and seeding on startup."""
    try:
        init_db(seed=True)
    except Exception as exc:
        logger.warning(f"Could not automatically initialize database on startup: {exc}")
    yield


app = FastAPI(
    title="Kopeyka AI API",
    description="Backend REST API for Kopeyka AI Personal Finance Management",
    version="0.2.0",
    lifespan=lifespan,
)

# CORS middleware allowing requests from React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount modular routers
app.include_router(transactions_router)
app.include_router(categories_router)
app.include_router(budgets_router)
app.include_router(analytics_router)


@app.get("/", tags=["Health"])
def home():
    """Health check / root endpoint."""
    return {
        "message": "Kopeyka AI API is running!",
        "version": "0.2.0",
        "docs": "/docs",
    }
