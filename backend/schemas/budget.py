"""Pydantic schemas for Budget validation, serialization, and calculations."""

import datetime as dt
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class BudgetBase(BaseModel):
    """Base budget attributes."""

    category_id: int = Field(
        ...,
        description="Foreign key ID of the expense category.",
        examples=[1],
    )
    monthly_limit: Decimal = Field(
        ...,
        gt=0,
        decimal_places=2,
        description="Monthly spending ceiling in EUR (must be strictly positive).",
        examples=[500.00],
    )
    month: int = Field(
        ...,
        ge=1,
        le=12,
        description="Calendar month (1 for January through 12 for December).",
        examples=[10],
    )
    year: int = Field(
        ...,
        ge=2000,
        le=2100,
        description="Calendar year.",
        examples=[2026],
    )


class BudgetCreate(BudgetBase):
    """Schema for creating a new monthly budget."""
    pass


class BudgetUpdate(BaseModel):
    """Schema for updating a budget limit or period (supports partial updates)."""

    monthly_limit: Optional[Decimal] = Field(
        default=None,
        gt=0,
        decimal_places=2,
        description="Updated monthly spending ceiling.",
    )
    month: Optional[int] = Field(
        default=None,
        ge=1,
        le=12,
        description="Updated calendar month.",
    )
    year: Optional[int] = Field(
        default=None,
        ge=2000,
        le=2100,
        description="Updated calendar year.",
    )


class BudgetResponse(BaseModel):
    """Schema for serialized budget with dynamic spending calculations."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., description="Owning account ID.")
    id: int = Field(..., description="Unique budget identifier.")
    category_id: int = Field(..., description="Category foreign key ID.")
    category_name: Optional[str] = Field(default=None, description="Resolved category name.")
    monthly_limit: Decimal = Field(..., description="Configured monthly limit.")
    month: int = Field(..., description="Applicable month.")
    year: int = Field(..., description="Applicable year.")
    created_at: dt.datetime = Field(..., description="Creation timestamp.")

    # Calculated financial metrics
    spent: Decimal = Field(
        default=Decimal("0.00"),
        description="Total actual expense spending in this category during the month.",
    )
    remaining: Decimal = Field(
        default=Decimal("0.00"),
        description="Remaining budget (monthly_limit - spent). Can be negative if over-budget.",
    )
    utilization_percentage: float = Field(
        default=0.0,
        description="Percentage of the monthly budget consumed so far.",
    )
    is_over_budget: bool = Field(
        default=False,
        description="True if total expenses exceed the monthly spending limit.",
    )
