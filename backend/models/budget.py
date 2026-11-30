"""Budget SQLAlchemy model."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from sqlalchemy import (
    Integer,
    DateTime,
    Numeric,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    func,
    event,
    select,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from backend.database.base import Base
from backend.models.ownership import OwnedRecord

if TYPE_CHECKING:
    from backend.models.category import Category


class Budget(OwnedRecord, Base):
    """Represents a monthly spending limit for a specific expense category."""

    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint(
            "category_id",
            "month",
            "year",
            name="uq_budget_category_month_year",
        ),
        CheckConstraint("monthly_limit > 0", name="check_positive_budget_limit"),
        CheckConstraint("month >= 1 AND month <= 12", name="check_budget_month"),
        CheckConstraint("year >= 2000 AND year <= 2100", name="check_budget_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("categories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    monthly_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    category: Mapped["Category"] = relationship(
        "Category",
        back_populates="budgets",
    )

    @validates("category")
    def validate_category(self, key: str, category: "Category") -> "Category":
        """Ensures budgets are only associated with expense categories when object is assigned."""
        if category and category.type != "expense":
            raise ValueError(
                f"Budgets can only be assigned to expense categories. "
                f"Category '{category.name}' has type '{category.type}'."
            )
        return category

    def __repr__(self) -> str:
        return (
            f"<Budget(id={self.id}, category_id={self.category_id}, "
            f"limit={self.monthly_limit}, period={self.year}-{self.month:02d})>"
        )


@event.listens_for(Budget, "before_insert")
@event.listens_for(Budget, "before_update")
def validate_budget_category_is_expense(mapper, connection, target: Budget) -> None:
    """Enforces expense-only budget rule even when category_id is assigned directly."""
    from backend.models.category import Category

    if target.category is not None:
        cat_type = target.category.type
        cat_name = target.category.name
    else:
        # Direct foreign key category_id was assigned without loading category object
        row = connection.execute(
            select(Category.type, Category.name).where(Category.id == target.category_id)
        ).first()
        if not row:
            raise ValueError(f"Category ID {target.category_id} does not exist.")
        cat_type, cat_name = row[0], row[1]

    if cat_type != "expense":
        raise ValueError(
            f"Budgets can only be assigned to expense categories. "
            f"Category '{cat_name}' has type '{cat_type}'."
        )

