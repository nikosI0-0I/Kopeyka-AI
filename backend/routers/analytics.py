"""FastAPI router for financial analytics and aggregations."""

from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.core.dependencies import get_scoped_db
from backend.schemas.analytics import (
    OverviewResponse,
    MonthlySummaryResponse,
    CategoryBreakdownResponse,
    MonthlyTrendsResponse,
    TopExpensesResponse,
    MonthlyComparisonResponse,
)
from backend.services.analytics_service import AnalyticsService

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)


@router.get(
    "/overview",
    response_model=OverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get overall financial health overview",
    description="Calculates cumulative total income, total expenses, net balance, and overall savings rate.",
)
def get_overview(db: Session = Depends(get_scoped_db)):
    return AnalyticsService.get_overview(db)


@router.get(
    "/monthly-summary",
    response_model=MonthlySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get monthly financial summary",
    description="Retrieves income, expenses, balance, savings rate, and transaction count for a specific month.",
)
def get_monthly_summary(
    month: int = Query(..., ge=1, le=12, description="Target calendar month (1-12)."),
    year: int = Query(..., ge=2000, le=2100, description="Target calendar year."),
    db: Session = Depends(get_scoped_db),
):
    return AnalyticsService.get_monthly_summary(db, month=month, year=year)


@router.get(
    "/category-breakdown",
    response_model=CategoryBreakdownResponse,
    status_code=status.HTTP_200_OK,
    summary="Get category-based spending or income breakdown",
    description="Groups transactions by category, calculating sums, proportions, and transaction counts.",
)
def get_category_breakdown(
    type: Literal["income", "expense"] = Query(
        "expense",
        description="Whether to analyze income or expense categories.",
    ),
    month: Optional[int] = Query(
        None,
        ge=1,
        le=12,
        description="Optional month filter.",
    ),
    year: Optional[int] = Query(
        None,
        ge=2000,
        le=2100,
        description="Optional year filter.",
    ),
    db: Session = Depends(get_scoped_db),
):
    return AnalyticsService.get_category_breakdown(
        db,
        category_type=type,
        month=month,
        year=year,
    )


@router.get(
    "/monthly-trends",
    response_model=MonthlyTrendsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get multi-month trends",
    description="Returns a chronological timeline of income, expenses, and savings rates across past months.",
)
def get_monthly_trends(
    months: int = Query(
        6,
        ge=1,
        le=60,
        description="Number of past calendar months to include in the timeline.",
    ),
    db: Session = Depends(get_scoped_db),
):
    return AnalyticsService.get_monthly_trends(db, months=months)


@router.get(
    "/top-expenses",
    response_model=TopExpensesResponse,
    status_code=status.HTTP_200_OK,
    summary="Get highest expense transactions",
    description="Retrieves the largest expense transactions in descending order.",
)
def get_top_expenses(
    limit: int = Query(
        5,
        ge=1,
        le=100,
        description="Maximum number of expense transactions to return.",
    ),
    month: Optional[int] = Query(
        None,
        ge=1,
        le=12,
        description="Optional month filter.",
    ),
    year: Optional[int] = Query(
        None,
        ge=2000,
        le=2100,
        description="Optional year filter.",
    ),
    db: Session = Depends(get_scoped_db),
):
    return AnalyticsService.get_top_expenses(
        db,
        limit=limit,
        month=month,
        year=year,
    )


@router.get(
    "/comparison",
    response_model=MonthlyComparisonResponse,
    status_code=status.HTTP_200_OK,
    summary="Month-over-month financial comparison",
    description="Compares the selected month against the immediately preceding month, calculating differences and percentage changes.",
)
def get_monthly_comparison(
    month: int = Query(..., ge=1, le=12, description="Selected month to compare."),
    year: int = Query(..., ge=2000, le=2100, description="Selected year to compare."),
    db: Session = Depends(get_scoped_db),
):
    return AnalyticsService.get_monthly_comparison(db, month=month, year=year)
