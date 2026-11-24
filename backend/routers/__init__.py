"""Routers export package."""

from backend.routers.transactions import router as transactions_router
from backend.routers.categories import router as categories_router
from backend.routers.budgets import router as budgets_router
from backend.routers.analytics import router as analytics_router
from backend.routers.ai import router as ai_router
from backend.routers.imports import router as imports_router

__all__ = [
    "transactions_router",
    "categories_router",
    "budgets_router",
    "analytics_router",
    "ai_router",
    "imports_router",
]
