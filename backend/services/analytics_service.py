"""Financial Analytics domain service performing aggregation, trends, and comparisons."""

from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Any
from sqlalchemy import func, extract
from sqlalchemy.orm import Session

from backend.models.category import Category
from backend.models.transaction import Transaction


class AnalyticsService:
    """Service layer encapsulating financial metrics and aggregations."""

    @staticmethod
    def get_overview(db: Session) -> Dict[str, Any]:
        """Calculates cumulative income, expenses, current net balance, and overall savings rate."""
        income_query = db.query(
            func.coalesce(func.sum(Transaction.amount), Decimal("0.00"))
        ).filter(Transaction.type == "income")
        total_income = Decimal(str(income_query.scalar() or "0.00"))

        expense_query = db.query(
            func.coalesce(func.sum(Transaction.amount), Decimal("0.00"))
        ).filter(Transaction.type == "expense")
        total_expenses = Decimal(str(expense_query.scalar() or "0.00"))

        total_tx = db.query(func.count(Transaction.id)).scalar() or 0

        balance = total_income - total_expenses
        if total_income > Decimal("0"):
            savings_rate = round(float((balance / total_income) * 100), 2)
        else:
            savings_rate = 0.0

        return {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "current_balance": balance,
            "savings_rate": savings_rate,
            "total_transactions": total_tx,
        }

    @staticmethod
    def get_monthly_summary(db: Session, month: int, year: int) -> Dict[str, Any]:
        """Calculates income, expenses, balance, and transaction count for a specific calendar month."""
        inc_q = db.query(
            func.coalesce(func.sum(Transaction.amount), Decimal("0.00"))
        ).filter(
            Transaction.type == "income",
            extract("year", Transaction.date) == year,
            extract("month", Transaction.date) == month,
        )
        income = Decimal(str(inc_q.scalar() or "0.00"))

        exp_q = db.query(
            func.coalesce(func.sum(Transaction.amount), Decimal("0.00"))
        ).filter(
            Transaction.type == "expense",
            extract("year", Transaction.date) == year,
            extract("month", Transaction.date) == month,
        )
        expenses = Decimal(str(exp_q.scalar() or "0.00"))

        tx_count = db.query(func.count(Transaction.id)).filter(
            extract("year", Transaction.date) == year,
            extract("month", Transaction.date) == month,
        ).scalar() or 0

        balance = income - expenses
        if income > Decimal("0"):
            savings_rate = round(float((balance / income) * 100), 2)
        else:
            savings_rate = 0.0

        return {
            "month": month,
            "year": year,
            "income": income,
            "expenses": expenses,
            "balance": balance,
            "savings_rate": savings_rate,
            "transaction_count": tx_count,
        }

    @staticmethod
    def get_category_breakdown(
        db: Session,
        category_type: str,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Groups transactions by category for income or expense, calculating sums and proportions."""
        query = db.query(
            Category.id.label("cat_id"),
            Category.name.label("cat_name"),
            func.coalesce(func.sum(Transaction.amount), Decimal("0.00")).label("cat_total"),
            func.count(Transaction.id).label("cat_count"),
        ).join(
            Transaction,
            Transaction.category_id == Category.id,
        ).filter(
            Transaction.type == category_type.lower(),
        )

        if year is not None:
            query = query.filter(extract("year", Transaction.date) == year)
        if month is not None:
            query = query.filter(extract("month", Transaction.date) == month)

        query = query.group_by(Category.id, Category.name).order_by(
            func.sum(Transaction.amount).desc()
        )
        rows = query.all()

        total_amount = sum((Decimal(str(r.cat_total)) for r in rows), Decimal("0.00"))

        categories_list = []
        for r in rows:
            amt = Decimal(str(r.cat_total))
            if total_amount > Decimal("0"):
                percentage = round(float((amt / total_amount) * 100), 2)
            else:
                percentage = 0.0

            categories_list.append({
                "category_id": r.cat_id,
                "category_name": r.cat_name,
                "total_amount": amt,
                "percentage": percentage,
                "transaction_count": r.cat_count,
            })

        return {
            "month": month,
            "year": year,
            "type": category_type.lower(),
            "total_amount": total_amount,
            "categories": categories_list,
        }

    @classmethod
    def get_monthly_trends(cls, db: Session, months: int = 6) -> Dict[str, Any]:
        """Generates a chronological multi-month financial trend, handling missing months with 0-fill."""
        today = date.today()
        # Build month/year list ending at current month
        periods = []
        cur_y, cur_m = today.year, today.month

        for i in range(months - 1, -1, -1):
            # Calculate calendar month offset backwards
            total_months = cur_y * 12 + (cur_m - 1) - i
            y = total_months // 12
            m = (total_months % 12) + 1
            periods.append((y, m))

        trends = []
        for y, m in periods:
            summary = cls.get_monthly_summary(db, month=m, year=y)
            trends.append({
                "year": y,
                "month": m,
                "period": f"{y}-{m:02d}",
                "income": summary["income"],
                "expenses": summary["expenses"],
                "balance": summary["balance"],
                "savings_rate": summary["savings_rate"],
            })

        return {
            "months_requested": months,
            "trends": trends,
        }

    @staticmethod
    def get_top_expenses(
        db: Session,
        limit: int = 5,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Returns the highest-value expense transactions in descending order."""
        query = db.query(Transaction).filter(Transaction.type == "expense")

        if year is not None:
            query = query.filter(extract("year", Transaction.date) == year)
        if month is not None:
            query = query.filter(extract("month", Transaction.date) == month)

        query = query.order_by(Transaction.amount.desc(), Transaction.id.desc())
        items = query.limit(limit).all()

        expenses_data = [
            {
                "id": t.id,
                "amount": t.amount,
                "description": t.description,
                "date": t.date,
                "category_id": t.category_id,
                "category_name": t.category.name if t.category else None,
            }
            for t in items
        ]

        return {
            "month": month,
            "year": year,
            "count": len(expenses_data),
            "expenses": expenses_data,
        }

    @staticmethod
    def _compute_change(current: Decimal, previous: Decimal) -> Dict[str, Any]:
        """Calculates absolute difference and safe percentage change."""
        diff = current - previous
        if previous > Decimal("0"):
            pct = round(float((diff / previous) * 100), 2)
        elif previous < Decimal("0"):
            pct = round(float((diff / abs(previous)) * 100), 2)
        else:
            pct = 100.0 if current > Decimal("0") else (0.0 if current == Decimal("0") else -100.0)

        return {
            "current": current,
            "previous": previous,
            "change_amount": diff,
            "change_percentage": pct,
        }

    @classmethod
    def get_monthly_comparison(cls, db: Session, month: int, year: int) -> Dict[str, Any]:
        """Compares financial metrics between selected month and the immediate preceding month."""
        if month == 1:
            prev_m = 12
            prev_y = year - 1
        else:
            prev_m = month - 1
            prev_y = year

        cur = cls.get_monthly_summary(db, month=month, year=year)
        prev = cls.get_monthly_summary(db, month=prev_m, year=prev_y)

        cur_inc, cur_exp, cur_bal = cur["income"], cur["expenses"], cur["balance"]
        prev_inc, prev_exp, prev_bal = prev["income"], prev["expenses"], prev["balance"]

        return {
            "current_month": month,
            "current_year": year,
            "previous_month": prev_m,
            "previous_year": prev_y,
            "current": {
                "income": cur_inc,
                "expenses": cur_exp,
                "balance": cur_bal,
            },
            "previous": {
                "income": prev_inc,
                "expenses": prev_exp,
                "balance": prev_bal,
            },
            "income_change": cls._compute_change(cur_inc, prev_inc),
            "expense_change": cls._compute_change(cur_exp, prev_exp),
            "balance_change": cls._compute_change(cur_bal, prev_bal),
        }
