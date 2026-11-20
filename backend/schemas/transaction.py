"""Pydantic schemas for Transaction validation, serialization, and frontend compatibility."""

import datetime as dt
from decimal import Decimal
from typing import Literal, Optional, Any
from pydantic import BaseModel, Field, ConfigDict, model_validator


class TransactionBase(BaseModel):
    """Base transaction schema containing core attributes."""

    amount: Decimal = Field(
        ...,
        gt=0,
        decimal_places=2,
        description="Transaction amount in EUR, must be strictly greater than 0.",
        examples=[48.50],
    )
    type: Literal["income", "expense"] = Field(
        ...,
        description="Whether the transaction represents incoming or outgoing funds.",
        examples=["expense"],
    )
    description: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Brief narrative explaining the transaction purpose.",
        examples=["Weekly grocery shopping"],
    )
    date: dt.date = Field(
        default_factory=dt.date.today,
        description="Date of the financial event.",
        examples=["2026-10-08"],
    )
    category_id: Optional[int] = Field(
        default=None,
        description="Foreign key ID referencing the categories table.",
        examples=[1],
    )

    # Optional compatibility inputs from existing React frontend
    name: Optional[str] = Field(
        default=None,
        description="Alternative attribute name for description used by React frontend.",
    )
    category: Optional[str] = Field(
        default=None,
        description="Category name (e.g. 'Food') optionally supplied by client instead of category_id.",
    )

    @model_validator(mode="before")
    @classmethod
    def reconcile_frontend_inputs(cls, data: Any) -> Any:
        """Adapts legacy frontend payload formats to the canonical backend schema."""
        if not isinstance(data, dict):
            return data

        # Map 'name' or 'title' to 'description' if description is omitted
        if not data.get("description"):
            if data.get("name"):
                data["description"] = data["name"]
            elif data.get("title"):
                data["description"] = data["title"]

        # Support signed numbers: negative amount indicates expense
        raw_amount = data.get("amount")
        if raw_amount is not None:
            try:
                dec_val = Decimal(str(raw_amount))
                if dec_val < 0:
                    data["amount"] = abs(dec_val)
                    if "type" not in data or not data["type"]:
                        data["type"] = "expense"
            except Exception:
                pass  # Let Pydantic type validator handle invalid format

        return data


class TransactionCreate(TransactionBase):
    """Schema for creating a new transaction."""
    pass


class TransactionUpdate(BaseModel):
    """Schema for updating an existing transaction (supports partial updates)."""

    amount: Optional[Decimal] = Field(
        default=None,
        gt=0,
        decimal_places=2,
        description="Updated transaction amount.",
    )
    type: Optional[Literal["income", "expense"]] = Field(
        default=None,
        description="Updated transaction type.",
    )
    description: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Updated description.",
    )
    name: Optional[str] = Field(
        default=None,
        description="Frontend alias for description.",
    )
    date: Optional[dt.date] = Field(
        default=None,
        description="Updated transaction date.",
    )
    category_id: Optional[int] = Field(
        default=None,
        description="Updated category foreign key ID.",
    )

    @model_validator(mode="before")
    @classmethod
    def reconcile_update_inputs(cls, data: Any) -> Any:
        if isinstance(data, dict) and not data.get("description") and data.get("name"):
            data["description"] = data["name"]
        return data


class TransactionResponse(BaseModel):
    """Schema for serialized transaction responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique database identifier.")
    amount: Decimal = Field(..., description="Monetary value.")
    type: Literal["income", "expense"] = Field(..., description="Income or expense classification.")
    description: str = Field(..., description="Transaction explanation.")
    date: dt.date = Field(..., description="Date of transaction.")
    category_id: int = Field(..., description="Category foreign key ID.")
    category_name: Optional[str] = Field(default=None, description="Resolved category name.")
    created_at: dt.datetime = Field(..., description="Record creation timestamp.")

    # Convenience attributes for direct React frontend compatibility
    name: str = Field(..., description="Mirror of description for React client.")
    signed_amount: float = Field(..., description="Signed float: negative for expenses, positive for income.")

    @model_validator(mode="before")
    @classmethod
    def populate_computed_fields(cls, data: Any) -> Any:
        """Pre-computes convenience properties for frontend consumption."""
        if hasattr(data, "__dict__"):
            desc = getattr(data, "description", "")
            amt = getattr(data, "amount", Decimal("0"))
            ttype = getattr(data, "type", "expense")
            cat_obj = getattr(data, "category", None)
            cat_name = cat_obj.name if cat_obj else None
            created = getattr(data, "created_at", None)

            return {
                "id": data.id,
                "amount": amt,
                "type": ttype,
                "description": desc,
                "date": data.date,
                "category_id": data.category_id,
                "category_name": cat_name,
                "created_at": created,
                "name": desc,
                "signed_amount": float(amt) if ttype == "income" else -float(amt),
            }
        elif isinstance(data, dict):
            desc = data.get("description", data.get("name", ""))
            amt = data.get("amount", Decimal("0"))
            ttype = data.get("type", "expense")
            if "name" not in data:
                data["name"] = desc
            if "signed_amount" not in data:
                data["signed_amount"] = float(amt) if ttype == "income" else -float(amt)
            return data

        return data
