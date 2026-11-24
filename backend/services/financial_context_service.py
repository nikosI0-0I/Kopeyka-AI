"""Financial Context Service preparing verified database figures for the AI assistant."""

from datetime import date
from decimal import Decimal
from typing import Any, Dict
from sqlalchemy.orm import Session

from backend.services.analytics_service import AnalyticsService
from backend.services.budget_service import BudgetService


class FinancialContextService:
    """Extracts, aggregates, and formats verified backend data into structured LLM context."""

    @classmethod
    def get_context_payload(cls, db: Session, target_date: date = None) -> Dict[str, Any]:
        """Collects verified financial metrics across overview, monthly, budgets, and categories."""
        if target_date is None:
            target_date = date.today()

        year = target_date.year
        month = target_date.month

        # Calculate previous month
        if month == 1:
            prev_month = 12
            prev_year = year - 1
        else:
            prev_month = month - 1
            prev_year = year

        # 1. Overview
        overview = AnalyticsService.get_overview(db)

        # 2. Current Month & Previous Month Summaries
        current_month_summary = AnalyticsService.get_monthly_summary(db, month=month, year=year)
        previous_month_summary = AnalyticsService.get_monthly_summary(db, month=prev_month, year=prev_year)

        # 3. Category Breakdowns (Current Month)
        expense_breakdown = AnalyticsService.get_category_breakdown(
            db, category_type="expense", month=month, year=year
        )
        income_breakdown = AnalyticsService.get_category_breakdown(
            db, category_type="income", month=month, year=year
        )

        # 4. Current Month Budgets
        budgets = BudgetService.get_budgets(db, month=month, year=year)

        # 5. Top Expenses (Current Month)
        top_expenses = AnalyticsService.get_top_expenses(db, limit=5, month=month, year=year)

        # 6. Trends (Last 3 Months)
        trends = AnalyticsService.get_monthly_trends(db, months=3)

        return {
            "period": {
                "current_month": month,
                "current_year": year,
                "previous_month": prev_month,
                "previous_year": prev_year,
                "today": target_date.isoformat(),
            },
            "overview": overview,
            "current_month": current_month_summary,
            "previous_month": previous_month_summary,
            "expense_categories": expense_breakdown["categories"],
            "income_categories": income_breakdown["categories"],
            "budgets": budgets,
            "top_expenses": top_expenses["expenses"],
            "recent_trends": trends["trends"],
        }

    @classmethod
    def format_context_for_prompt(cls, db: Session, target_date: date = None) -> str:
        """Formats the verified financial data into clear, human-readable prompt text."""
        data = cls.get_context_payload(db, target_date=target_date)
        p = data["period"]
        ov = data["overview"]
        cm = data["current_month"]
        pm = data["previous_month"]

        lines = [
            f"=== VERIFIED FINANCIAL CONTEXT (As of {p['today']}) ===",
            "",
            "1. CUMULATIVE ALL-TIME OVERVIEW:",
            f"- Total Income: €{ov['total_income']}",
            f"- Total Expenses: €{ov['total_expenses']}",
            f"- Current Net Balance: €{ov['current_balance']}",
            f"- Overall Savings Rate: {ov['savings_rate']}%",
            f"- Total Recorded Transactions: {ov['total_transactions']}",
            "",
            f"2. CURRENT MONTH SUMMARY ({p['current_year']}-{p['current_month']:02d}):",
            f"- Income: €{cm['income']}",
            f"- Expenses: €{cm['expenses']}",
            f"- Net Balance: €{cm['balance']}",
            f"- Savings Rate: {cm['savings_rate']}%",
            f"- Transactions Count: {cm['transaction_count']}",
            "",
            f"3. PREVIOUS MONTH SUMMARY ({p['previous_year']}-{p['previous_month']:02d}):",
            f"- Income: €{pm['income']}",
            f"- Expenses: €{pm['expenses']}",
            f"- Net Balance: €{pm['balance']}",
            f"- Savings Rate: {pm['savings_rate']}%",
            "",
            "4. CURRENT MONTH EXPENSE BREAKDOWN BY CATEGORY:",
        ]

        if data["expense_categories"]:
            for cat in data["expense_categories"]:
                lines.append(
                    f"- {cat['category_name']}: €{cat['total_amount']} "
                    f"({cat['percentage']}% of expenses, {cat['transaction_count']} txs)"
                )
        else:
            lines.append("- No expense transactions recorded for this month.")

        lines.extend([
            "",
            "5. CURRENT MONTH INCOME BREAKDOWN BY CATEGORY:",
        ])

        if data["income_categories"]:
            for cat in data["income_categories"]:
                lines.append(
                    f"- {cat['category_name']}: €{cat['total_amount']} "
                    f"({cat['percentage']}% of income, {cat['transaction_count']} txs)"
                )
        else:
            lines.append("- No income transactions recorded for this month.")

        lines.extend([
            "",
            "6. MONTHLY BUDGET LIMITS AND ACTUAL UTILIZATION:",
        ])

        if data["budgets"]:
            for b in data["budgets"]:
                status_str = "EXCEEDED!" if b["is_over_budget"] else "Within limit"
                lines.append(
                    f"- {b['category_name']}: Limit €{b['monthly_limit']}, Spent €{b['spent']}, "
                    f"Remaining €{b['remaining']} ({b['utilization_percentage']}% used - {status_str})"
                )
        else:
            lines.append("- No monthly budgets are currently configured for this month.")

        lines.extend([
            "",
            "7. TOP EXPENSES THIS MONTH:",
        ])

        if data["top_expenses"]:
            for tx in data["top_expenses"]:
                cat_name = tx["category_name"] or f"Category {tx['category_id']}"
                lines.append(
                    f"- {tx['date']}: €{tx['amount']} on '{tx['description']}' ({cat_name})"
                )
        else:
            lines.append("- No major expenses recorded this month.")

        lines.append("=== END OF VERIFIED FINANCIAL CONTEXT ===")
        return "\n".join(lines)
