"""Financial Context Service — re-exported from ai_service for backward compatibility."""

# FinancialContextService was merged into ai_service.py.
# This module re-exports it so existing imports remain valid.
from backend.services.ai_service import FinancialContextService

__all__ = ["FinancialContextService"]
