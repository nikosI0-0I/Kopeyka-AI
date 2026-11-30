"""Validated planned-expense payloads."""
from datetime import date
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class CalendarCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=150)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    date: date
    notes: str = Field(default="", max_length=1000)
    is_paid: bool = False


class CalendarResponse(CalendarCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
