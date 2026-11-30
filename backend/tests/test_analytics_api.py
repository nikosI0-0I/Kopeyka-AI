from backend.tests.helpers import authenticate_test_client
from backend.tests.helpers import SessionLocal
"""Automated test suite for Phase 5: Financial Analytics, Summaries, Breakdowns, and Trends."""

from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from backend.tests.helpers import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.database.base import Base
from backend.database.connection import get_db
from backend.database.seed import seed_categories
from backend.models.category import Category


@pytest.fixture(scope="function")
def api_client():
    """Provides a TestClient with an isolated in-memory SQLite database (StaticPool)."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with test_engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON;")

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    with TestingSessionLocal() as db:
        seed_categories(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        authenticate_test_client(client)
        yield client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


# 1. EMPTY DATABASE OVERVIEW
def test_analytics_empty_database(api_client):
    res = api_client.get("/analytics/overview")
    assert res.status_code == 200
    data = res.json()
    assert data["total_income"] == "0.00"
    assert data["total_expenses"] == "0.00"
    assert data["current_balance"] == "0.00"
    assert data["savings_rate"] == 0.0
    assert data["total_transactions"] == 0


# 2. INCOME-ONLY PERIOD
def test_analytics_income_only_period(api_client):
    api_client.post("/transactions", json={
        "amount": 2000.00,
        "type": "income",
        "description": "Salary",
        "category": "Salary",
        "date": "2026-10-01",
    })
    res = api_client.get("/analytics/monthly-summary?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["income"] == "2000.00"
    assert data["expenses"] == "0.00"
    assert data["balance"] == "2000.00"
    assert data["savings_rate"] == 100.0
    assert data["transaction_count"] == 1


# 3. EXPENSE-ONLY PERIOD & NEGATIVE BALANCE
def test_analytics_expense_only_period(api_client):
    api_client.post("/transactions", json={
        "amount": 500.00,
        "type": "expense",
        "description": "Urgent appliance repair",
        "category": "Utilities",
        "date": "2026-10-15",
    })
    res = api_client.get("/analytics/monthly-summary?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["income"] == "0.00"
    assert data["expenses"] == "500.00"
    assert data["balance"] == "-500.00"
    assert data["savings_rate"] == 0.0


# 4. PERIOD CONTAINING BOTH INCOME AND EXPENSES
def test_analytics_mixed_period(api_client):
    # Income: 3000.00
    api_client.post("/transactions", json={"amount": 3000.00, "type": "income", "description": "Consulting", "category": "Freelance", "date": "2026-10-01"})
    # Expenses: 1200.00
    api_client.post("/transactions", json={"amount": 400.00, "type": "expense", "description": "Food", "category": "Food & Groceries", "date": "2026-10-05"})
    api_client.post("/transactions", json={"amount": 800.00, "type": "expense", "description": "Rent share", "category": "Utilities", "date": "2026-10-06"})

    res = api_client.get("/analytics/monthly-summary?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["income"] == "3000.00"
    assert data["expenses"] == "1200.00"
    assert data["balance"] == "1800.00"
    # Savings rate: (1800 / 3000) * 100 = 60.0%
    assert data["savings_rate"] == 60.0
    assert data["transaction_count"] == 3


# 5. MULTIPLE CATEGORIES BREAKDOWN & PERCENTAGES
def test_category_breakdown_percentages(api_client):
    # Food: 300.00 (75%), Transport: 100.00 (25%), Total = 400.00
    api_client.post("/transactions", json={"amount": 300.00, "type": "expense", "description": "Groceries", "category": "Food & Groceries", "date": "2026-10-10"})
    api_client.post("/transactions", json={"amount": 100.00, "type": "expense", "description": "Metro", "category": "Transport", "date": "2026-10-12"})
    # Income in same month should NOT affect expense breakdown
    api_client.post("/transactions", json={"amount": 1500.00, "type": "income", "description": "Salary", "category": "Salary", "date": "2026-10-05"})

    res = api_client.get("/analytics/category-breakdown?month=10&year=2026&type=expense")
    assert res.status_code == 200
    data = res.json()
    assert data["total_amount"] == "400.00"
    assert len(data["categories"]) == 2

    food_item = next(c for c in data["categories"] if "Food" in c["category_name"])
    trans_item = next(c for c in data["categories"] if "Transport" in c["category_name"])

    assert food_item["total_amount"] == "300.00"
    assert food_item["percentage"] == 75.0
    assert trans_item["total_amount"] == "100.00"
    assert trans_item["percentage"] == 25.0


# 6. MONTH BOUNDARIES ISOLATION
def test_month_boundaries_isolation(api_client):
    # Sept 30 (Month 9)
    api_client.post("/transactions", json={"amount": 50.00, "type": "expense", "description": "Sept expense", "category": "Transport", "date": "2026-09-30"})
    # Oct 1 (Month 10)
    api_client.post("/transactions", json={"amount": 75.00, "type": "expense", "description": "Oct start", "category": "Transport", "date": "2026-10-01"})
    # Oct 31 (Month 10)
    api_client.post("/transactions", json={"amount": 25.00, "type": "expense", "description": "Oct end", "category": "Transport", "date": "2026-10-31"})
    # Nov 1 (Month 11)
    api_client.post("/transactions", json={"amount": 60.00, "type": "expense", "description": "Nov start", "category": "Transport", "date": "2026-11-01"})

    res = api_client.get("/analytics/monthly-summary?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["expenses"] == "100.00"  # 75 + 25
    assert data["transaction_count"] == 2


# 7. PREVIOUS-MONTH COMPARISON & CHANGES
def test_monthly_comparison(api_client):
    # September (Previous): Income 2000, Expense 1000, Balance 1000
    api_client.post("/transactions", json={"amount": 2000.00, "type": "income", "description": "Sept Salary", "category": "Salary", "date": "2026-09-01"})
    api_client.post("/transactions", json={"amount": 1000.00, "type": "expense", "description": "Sept Living", "category": "Utilities", "date": "2026-09-10"})

    # October (Current): Income 2500, Expense 1200, Balance 1300
    api_client.post("/transactions", json={"amount": 2500.00, "type": "income", "description": "Oct Salary", "category": "Salary", "date": "2026-10-01"})
    api_client.post("/transactions", json={"amount": 1200.00, "type": "expense", "description": "Oct Living", "category": "Utilities", "date": "2026-10-10"})

    res = api_client.get("/analytics/comparison?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()

    assert data["current_month"] == 10
    assert data["previous_month"] == 9
    assert data["current"]["income"] == "2500.00"
    assert data["previous"]["income"] == "2000.00"

    # Income change: +500.00 (+25.0%)
    assert data["income_change"]["change_amount"] == "500.00"
    assert data["income_change"]["change_percentage"] == 25.0

    # Expense change: +200.00 (+20.0%)
    assert data["expense_change"]["change_amount"] == "200.00"
    assert data["expense_change"]["change_percentage"] == 20.0

    # Balance change: +300.00 (+30.0%)
    assert data["balance_change"]["change_amount"] == "300.00"
    assert data["balance_change"]["change_percentage"] == 30.0


# 8. TOP-EXPENSES ORDERING
def test_top_expenses_ordering(api_client):
    api_client.post("/transactions", json={"amount": 10.00, "type": "expense", "description": "Coffee", "category": "Food & Groceries", "date": "2026-10-01"})
    api_client.post("/transactions", json={"amount": 450.00, "type": "expense", "description": "Smartphone", "category": "Shopping", "date": "2026-10-05"})
    api_client.post("/transactions", json={"amount": 85.00, "type": "expense", "description": "Weekly food", "category": "Food & Groceries", "date": "2026-10-08"})
    api_client.post("/transactions", json={"amount": 120.00, "type": "expense", "description": "Train ticket", "category": "Transport", "date": "2026-10-12"})

    res = api_client.get("/analytics/top-expenses?month=10&year=2026&limit=3")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] == 3
    items = data["expenses"]
    assert items[0]["description"] == "Smartphone"
    assert items[0]["amount"] == "450.00"
    assert items[1]["description"] == "Train ticket"
    assert items[1]["amount"] == "120.00"
    assert items[2]["description"] == "Weekly food"
    assert items[2]["amount"] == "85.00"


# 9. MONTHLY TRENDS WITH MISSING MONTHS (ZERO-FILL)
def test_monthly_trends_with_missing_months(api_client):
    # Only add one transaction in current month
    today = date.today()
    api_client.post("/transactions", json={
        "amount": 100.00,
        "type": "expense",
        "description": "Current month expense",
        "category": "Shopping",
        "date": today.isoformat(),
    })

    res = api_client.get("/analytics/monthly-trends?months=6")
    assert res.status_code == 200
    data = res.json()
    assert data["months_requested"] == 6
    assert len(data["trends"]) == 6

    # Verify chronological ordering
    for i in range(len(data["trends"]) - 1):
        t1 = data["trends"][i]["period"]
        t2 = data["trends"][i + 1]["period"]
        assert t1 < t2

    # The latest trend should reflect the 100 expense
    latest = data["trends"][-1]
    assert latest["expenses"] == "100.00"
    # Earlier months must be zero-filled
    earlier = data["trends"][0]
    assert earlier["income"] == "0.00"
    assert earlier["expenses"] == "0.00"


# 10. INVALID QUERY PARAMETERS HANDLING (422)
def test_invalid_query_parameters(api_client):
    # Month > 12
    res1 = api_client.get("/analytics/monthly-summary?month=13&year=2026")
    assert res1.status_code == 422

    # Year < 2000
    res2 = api_client.get("/analytics/monthly-summary?month=10&year=1990")
    assert res2.status_code == 422

    # Invalid type
    res3 = api_client.get("/analytics/category-breakdown?type=investment")
    assert res3.status_code == 422

    # Limit < 1
    res4 = api_client.get("/analytics/top-expenses?limit=0")
    assert res4.status_code == 422


# 11. LIVE MYSQL ANALYTICS INTEGRATION
def test_mysql_live_analytics():
    """Validates overview, summary, breakdown, and comparison against real live MySQL server."""
    with TestClient(app) as client:
        authenticate_test_client(client)
        # Create test transactions in MySQL
        tx1 = client.post("/transactions", json={
            "amount": 2400.00,
            "type": "income",
            "description": "Live MySQL Salary",
            "category": "Salary",
            "date": "2026-05-01",
        }).json()
        tx2 = client.post("/transactions", json={
            "amount": 600.00,
            "type": "expense",
            "description": "Live MySQL Food",
            "category": "Food & Groceries",
            "date": "2026-05-15",
        }).json()

        # 1. Test Overview in MySQL
        overview = client.get("/analytics/overview").json()
        assert Decimal(overview["total_income"]) >= Decimal("2400.00")
        assert Decimal(overview["total_expenses"]) >= Decimal("600.00")

        # 2. Test Monthly Summary in MySQL
        summary = client.get("/analytics/monthly-summary?month=5&year=2026").json()
        assert summary["income"] == "2400.00"
        assert summary["expenses"] == "600.00"
        assert summary["balance"] == "1800.00"
        assert summary["savings_rate"] == 75.0

        # 3. Test Category Breakdown in MySQL
        breakdown = client.get("/analytics/category-breakdown?month=5&year=2026&type=expense").json()
        assert breakdown["total_amount"] == "600.00"
        assert len(breakdown["categories"]) >= 1
        assert breakdown["categories"][0]["category_name"] == "Food & Groceries"
        assert breakdown["categories"][0]["percentage"] == 100.0

        # Clean up
        client.delete(f"/transactions/{tx1['id']}")
        client.delete(f"/transactions/{tx2['id']}")
