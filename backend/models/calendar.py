"""Planned expenses remain separate from posted transactions."""
from datetime import date
from decimal import Decimal
from sqlalchemy import Boolean, CheckConstraint, Date, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from backend.database.base import Base
from backend.models.ownership import OwnedRecord


class CalendarEvent(OwnedRecord, Base):
    __tablename__ = "calendar_events"
    __table_args__ = (CheckConstraint("amount > 0", name="check_calendar_amount"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    date: Mapped[date] = mapped_column(Date, index=True)
    notes: Mapped[str] = mapped_column(String(1000), default="")
    is_paid: Mapped[bool] = mapped_column(Boolean, default=False)
