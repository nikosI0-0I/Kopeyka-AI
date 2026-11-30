"""Pydantic schemas for Category validation and serialization."""

import datetime as dt
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class CategoryBase(BaseModel):
    """Base category attributes."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Unique name for the category (e.g. 'Food & Groceries', 'Salary').",
        examples=["Utilities"],
    )
    type: Literal["income", "expense"] = Field(
        ...,
        description="Whether this category is for income or expense transactions.",
        examples=["expense"],
    )


class CategoryCreate(CategoryBase):
    """Schema for creating a new category."""
    pass


class CategoryUpdate(BaseModel):
    """Schema for partially updating a category."""

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Updated name.",
    )
    type: Optional[Literal["income", "expense"]] = Field(
        default=None,
        description="Updated classification.",
    )


class CategoryResponse(BaseModel):
    """Schema for category responses."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., description="Owning account ID.")
    id: int = Field(..., description="Unique category identifier.")
    name: str = Field(..., description="Category name.")
    type: Literal["income", "expense"] = Field(..., description="Category type.")
    created_at: dt.datetime = Field(..., description="Creation timestamp.")
