"""Pydantic schemas for financial analytics, aggregations, trends, and comparisons."""

import datetime as dt
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class OverviewResponse(BaseModel):
    """Overall financial health overview."""

    model_config = ConfigDict(from_attributes=True)

    total_income: Decimal = Field(..., description="Cumulative total income.")
    total_expenses: Decimal = Field(..., description="Cumulative total expenses.")
    current_balance: Decimal = Field(..., description="Current available balance (income - expenses).")
    savings_rate: float = Field(
        ...,
        description="Savings rate as percentage: ((income - expenses) / income) * 100. 0.0 if income is 0.",
    )
    total_transactions: int = Field(..., description="Total count of all recorded transactions.")


class MonthlySummaryResponse(BaseModel):
    """Financial summary for a specific calendar month."""

    model_config = ConfigDict(from_attributes=True)

    month: int = Field(..., ge=1, le=12, description="Calendar month.")
    year: int = Field(..., ge=2000, le=2100, description="Calendar year.")
    income: Decimal = Field(..., description="Total income earned in this month.")
    expenses: Decimal = Field(..., description="Total expenses incurred in this month.")
    balance: Decimal = Field(..., description="Net monthly savings/balance (income - expenses).")
    savings_rate: float = Field(..., description="Monthly savings percentage.")
    transaction_count: int = Field(..., description="Total number of transactions in this month.")


class CategoryBreakdownItem(BaseModel):
    """Breakdown metrics for an individual category."""

    model_config = ConfigDict(from_attributes=True)

    category_id: int = Field(..., description="Category foreign key identifier.")
    category_name: str = Field(..., description="Name of the category.")
    total_amount: Decimal = Field(..., description="Total sum of transactions in this category.")
    percentage: float = Field(
        ...,
        description="Share of this category against the total for the selected type (0.0 to 100.0).",
    )
    transaction_count: int = Field(..., description="Number of transactions in this category.")


class CategoryBreakdownResponse(BaseModel):
    """Complete category breakdown for a period and transaction type."""

    model_config = ConfigDict(from_attributes=True)

    month: Optional[int] = Field(default=None, description="Filtered month, or null for all-time.")
    year: Optional[int] = Field(default=None, description="Filtered year, or null for all-time.")
    type: Literal["income", "expense"] = Field(..., description="Transaction type analyzed.")
    total_amount: Decimal = Field(..., description="Overall sum across all categories of this type.")
    categories: List[CategoryBreakdownItem] = Field(
        default_factory=list,
        description="Category items sorted by total_amount descending.",
    )


class MonthlyTrendItem(BaseModel):
    """Financial figures for a single month within a trend timeline."""

    model_config = ConfigDict(from_attributes=True)

    year: int = Field(..., description="Calendar year.")
    month: int = Field(..., description="Calendar month.")
    period: str = Field(..., description="Period string formatted as YYYY-MM.")
    income: Decimal = Field(..., description="Total monthly income.")
    expenses: Decimal = Field(..., description="Total monthly expenses.")
    balance: Decimal = Field(..., description="Monthly net balance (income - expenses).")
    savings_rate: float = Field(..., description="Monthly savings rate percentage.")


class MonthlyTrendsResponse(BaseModel):
    """Chronological monthly trend timeline."""

    model_config = ConfigDict(from_attributes=True)

    months_requested: int = Field(..., description="Number of months included in the trend analysis.")
    trends: List[MonthlyTrendItem] = Field(..., description="Chronological monthly data points.")


class TopExpenseItem(BaseModel):
    """Detailed record of a major expense transaction."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Transaction ID.")
    amount: Decimal = Field(..., description="Expense amount.")
    description: str = Field(..., description="Description narrative.")
    date: dt.date = Field(..., description="Transaction date.")
    category_id: int = Field(..., description="Category ID.")
    category_name: Optional[str] = Field(default=None, description="Category name.")


class TopExpensesResponse(BaseModel):
    """List of largest expense transactions for a period."""

    model_config = ConfigDict(from_attributes=True)

    month: Optional[int] = Field(default=None, description="Filtered month, or null for all-time.")
    year: Optional[int] = Field(default=None, description="Filtered year, or null for all-time.")
    count: int = Field(..., description="Number of top expenses returned.")
    expenses: List[TopExpenseItem] = Field(..., description="List of top expenses sorted by amount descending.")


class MetricChange(BaseModel):
    """Comparison metric showing current, previous, and percentage change."""

    model_config = ConfigDict(from_attributes=True)

    current: Decimal = Field(..., description="Current month value.")
    previous: Decimal = Field(..., description="Previous month value.")
    change_amount: Decimal = Field(..., description="Absolute change (current - previous).")
    change_percentage: float = Field(
        ...,
        description="Percentage change relative to previous period. Handles 0 base values safely.",
    )


class PeriodMetrics(BaseModel):
    """Income, expenses, and balance for a single period."""

    model_config = ConfigDict(from_attributes=True)

    income: Decimal = Field(..., description="Period total income.")
    expenses: Decimal = Field(..., description="Period total expenses.")
    balance: Decimal = Field(..., description="Period net balance.")


class MonthlyComparisonResponse(BaseModel):
    """Month-over-month financial comparison."""

    model_config = ConfigDict(from_attributes=True)

    current_month: int = Field(..., description="Selected current month.")
    current_year: int = Field(..., description="Selected current year.")
    previous_month: int = Field(..., description="Preceding month.")
    previous_year: int = Field(..., description="Preceding year.")
    current: PeriodMetrics = Field(..., description="Current month metrics.")
    previous: PeriodMetrics = Field(..., description="Previous month metrics.")
    income_change: MetricChange = Field(..., description="Income difference and growth %.")
    expense_change: MetricChange = Field(..., description="Expense difference and growth %.")
    balance_change: MetricChange = Field(..., description="Balance difference and growth %.")
