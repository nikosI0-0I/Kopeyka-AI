"""Budget domain service handling budget creation, uniqueness rules, and real-time calculations."""

from decimal import Decimal
from typing import Dict, List, Optional, Any
from sqlalchemy import func, extract
from sqlalchemy.orm import Session

from backend.models.category import Category
from backend.models.budget import Budget
from backend.models.transaction import Transaction
from backend.schemas.budget import BudgetCreate, BudgetUpdate


class BudgetService:
    """Service layer managing budgets and spending calculations."""

    @staticmethod
    def calculate_budget_metrics(db: Session, budget: Budget) -> Dict[str, Any]:
        """Calculates total spent, remaining, utilization %, and over-budget status

        using actual expense transactions matching the budget's category, month, and year.
        """
        # Strictly aggregate expense transactions within the budget's category and calendar period
        spending_query = db.query(
            func.coalesce(func.sum(Transaction.amount), Decimal("0.00"))
        ).filter(
            Transaction.category_id == budget.category_id,
            Transaction.type == "expense",
            extract("year", Transaction.date) == budget.year,
            extract("month", Transaction.date) == budget.month,
        )

        spent_raw = spending_query.scalar()
        spent = Decimal(str(spent_raw)) if spent_raw is not None else Decimal("0.00")
        remaining = budget.monthly_limit - spent

        if budget.monthly_limit > Decimal("0"):
            utilization = round(float((spent / budget.monthly_limit) * 100), 2)
        else:
            utilization = 0.0

        is_over = spent > budget.monthly_limit
        category_name = budget.category.name if budget.category else None

        return {
            "id": budget.id,
            "user_id": budget.user_id,
            "category_id": budget.category_id,
            "category_name": category_name,
            "monthly_limit": budget.monthly_limit,
            "month": budget.month,
            "year": budget.year,
            "created_at": budget.created_at,
            "spent": spent,
            "remaining": remaining,
            "utilization_percentage": utilization,
            "is_over_budget": is_over,
        }

    @classmethod
    def create_budget(cls, db: Session, payload: BudgetCreate) -> Dict[str, Any]:
        """Creates a new budget, enforcing expense-only and uniqueness constraints."""
        category = db.query(Category).filter(Category.id == payload.category_id).first()
        if not category:
            raise ValueError(f"Category with ID {payload.category_id} does not exist.")

        if category.type != "expense":
            raise ValueError(
                f"Budgets can only be assigned to expense categories. "
                f"Category '{category.name}' has type '{category.type}'."
            )

        # Check for existing budget for the same category, month, and year
        existing = db.query(Budget).filter(
            Budget.category_id == payload.category_id,
            Budget.month == payload.month,
            Budget.year == payload.year,
        ).first()

        if existing:
            raise ValueError(
                f"A budget for category '{category.name}' in {payload.year}-{payload.month:02d} already exists."
            )

        budget = Budget(
            category_id=payload.category_id,
            user_id=category.user_id,
            monthly_limit=payload.monthly_limit,
            month=payload.month,
            year=payload.year,
        )
        db.add(budget)
        db.commit()
        db.refresh(budget)

        return cls.calculate_budget_metrics(db, budget)

    @classmethod
    def get_budgets(
        cls,
        db: Session,
        month: Optional[int] = None,
        year: Optional[int] = None,
        category_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves budgets with financial calculations, supporting filtering."""
        query = db.query(Budget)

        if month is not None:
            query = query.filter(Budget.month == month)
        if year is not None:
            query = query.filter(Budget.year == year)
        if category_id is not None:
            query = query.filter(Budget.category_id == category_id)

        query = query.order_by(Budget.year.desc(), Budget.month.desc(), Budget.id.asc())
        budgets = query.all()

        return [cls.calculate_budget_metrics(db, b) for b in budgets]

    @classmethod
    def get_budget_by_id(cls, db: Session, budget_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves a single budget with dynamic calculations."""
        budget = db.query(Budget).filter(Budget.id == budget_id).first()
        if not budget:
            return None
        return cls.calculate_budget_metrics(db, budget)

    @classmethod
    def update_budget(
        cls,
        db: Session,
        budget_id: int,
        payload: BudgetUpdate,
    ) -> Optional[Dict[str, Any]]:
        """Updates a budget and recalculates metrics."""
        budget = db.query(Budget).filter(Budget.id == budget_id).first()
        if not budget:
            return None

        update_data = payload.model_dump(exclude_unset=True)

        new_month = update_data.get("month", budget.month)
        new_year = update_data.get("year", budget.year)

        if new_month != budget.month or new_year != budget.year:
            conflict = db.query(Budget).filter(
                Budget.category_id == budget.category_id,
                Budget.month == new_month,
                Budget.year == new_year,
                Budget.id != budget_id,
            ).first()
            if conflict:
                cat_name = budget.category.name if budget.category else f"ID {budget.category_id}"
                raise ValueError(
                    f"A budget for category '{cat_name}' in {new_year}-{new_month:02d} already exists."
                )

        for key, value in update_data.items():
            if value is not None and hasattr(budget, key):
                setattr(budget, key, value)

        db.commit()
        db.refresh(budget)
        return cls.calculate_budget_metrics(db, budget)

    @staticmethod
    def delete_budget(db: Session, budget_id: int) -> bool:
        """Deletes a budget."""
        budget = db.query(Budget).filter(Budget.id == budget_id).first()
        if not budget:
            return False
        db.delete(budget)
        db.commit()
        return True
