from backend.tests.helpers import authenticate_test_client
from backend.tests.helpers import SessionLocal
"""Automated test suite for Phase 4: Category and Budget Management & Real-time Calculations."""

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
from backend.models.budget import Budget
from backend.models.transaction import Transaction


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


# 1. CATEGORY CREATION
def test_create_category(api_client):
    # Expense category
    res1 = api_client.post("/categories", json={"name": "Gym & Fitness", "type": "expense"})
    assert res1.status_code == 201
    assert res1.json()["name"] == "Gym & Fitness"
    assert res1.json()["type"] == "expense"

    # Income category
    res2 = api_client.post("/categories", json={"name": "Dividends", "type": "income"})
    assert res2.status_code == 201
    assert res2.json()["name"] == "Dividends"
    assert res2.json()["type"] == "income"


# 2. CATEGORY RETRIEVAL & FILTERING
def test_retrieve_categories_and_filter_by_type(api_client):
    # Retrieve all
    all_res = api_client.get("/categories")
    assert all_res.status_code == 200
    all_cats = all_res.json()
    assert len(all_cats) >= 11  # Standard seed

    # Filter by expense
    exp_res = api_client.get("/categories?type=expense")
    assert exp_res.status_code == 200
    for cat in exp_res.json():
        assert cat["type"] == "expense"

    # Filter by income
    inc_res = api_client.get("/categories?type=income")
    assert inc_res.status_code == 200
    for cat in inc_res.json():
        assert cat["type"] == "income"

    # Retrieve by ID
    cat_id = all_cats[0]["id"]
    single_res = api_client.get(f"/categories/{cat_id}")
    assert single_res.status_code == 200
    assert single_res.json()["id"] == cat_id


# 3. CATEGORY UPDATES
def test_update_category(api_client):
    create_res = api_client.post("/categories", json={"name": "Old Category", "type": "expense"})
    cat_id = create_res.json()["id"]

    update_res = api_client.put(f"/categories/{cat_id}", json={"name": "Renamed Category"})
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Renamed Category"


# 4. DUPLICATE CATEGORY PREVENTION
def test_duplicate_category_prevention(api_client):
    api_client.post("/categories", json={"name": "Streaming Services", "type": "expense"})
    # Attempt to create duplicate (case-insensitive)
    dup_res = api_client.post("/categories", json={"name": "streaming services", "type": "expense"})
    assert dup_res.status_code == 422
    assert "already exists" in dup_res.json()["detail"]


# 5. CATEGORY DELETION RESTRICTIONS (RESTRICT)
def test_category_deletion_restrictions(api_client):
    # Create category and associate transaction
    cat_res = api_client.post("/categories", json={"name": "Restricted Cat", "type": "expense"})
    cat_id = cat_res.json()["id"]

    api_client.post("/transactions", json={
        "amount": 10.00,
        "type": "expense",
        "description": "Test item",
        "category_id": cat_id,
        "date": "2026-10-10",
    })

    # Attempt to delete category referenced by transaction
    del_res = api_client.delete(f"/categories/{cat_id}")
    assert del_res.status_code == 409
    assert "referenced by existing transactions" in del_res.json()["detail"]

    # Delete unreferenced category succeeds
    free_cat = api_client.post("/categories", json={"name": "Free Cat", "type": "expense"}).json()["id"]
    free_del = api_client.delete(f"/categories/{free_cat}")
    assert free_del.status_code == 200


# 6. BUDGET CREATION
def test_create_budget(api_client):
    cats = api_client.get("/categories?type=expense").json()
    food_id = next(c["id"] for c in cats if "Food" in c["name"])

    budget_payload = {
        "category_id": food_id,
        "monthly_limit": 400.00,
        "month": 10,
        "year": 2026,
    }
    res = api_client.post("/budgets", json=budget_payload)
    assert res.status_code == 201
    data = res.json()
    assert data["category_id"] == food_id
    assert data["monthly_limit"] == "400.00"
    assert data["month"] == 10
    assert data["year"] == 2026
    assert data["spent"] == "0.00"
    assert data["remaining"] == "400.00"
    assert data["utilization_percentage"] == 0.0
    assert data["is_over_budget"] is False


# 7. BUDGET RETRIEVAL
def test_retrieve_budgets(api_client):
    cats = api_client.get("/categories?type=expense").json()
    cat1_id = cats[0]["id"]
    cat2_id = cats[1]["id"]

    api_client.post("/budgets", json={"category_id": cat1_id, "monthly_limit": 300.00, "month": 10, "year": 2026})
    api_client.post("/budgets", json={"category_id": cat2_id, "monthly_limit": 150.00, "month": 10, "year": 2026})

    # List all
    list_res = api_client.get("/budgets?month=10&year=2026")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 2


# 8. BUDGET UPDATES
def test_update_budget(api_client):
    cats = api_client.get("/categories?type=expense").json()
    cat_id = cats[0]["id"]

    created = api_client.post("/budgets", json={"category_id": cat_id, "monthly_limit": 200.00, "month": 11, "year": 2026}).json()
    budget_id = created["id"]

    update_res = api_client.put(f"/budgets/{budget_id}", json={"monthly_limit": 250.00})
    assert update_res.status_code == 200
    assert update_res.json()["monthly_limit"] == "250.00"


# 9. BUDGET DELETION
def test_delete_budget(api_client):
    cats = api_client.get("/categories?type=expense").json()
    created = api_client.post("/budgets", json={"category_id": cats[0]["id"], "monthly_limit": 100.00, "month": 12, "year": 2026}).json()
    b_id = created["id"]

    del_res = api_client.delete(f"/budgets/{b_id}")
    assert del_res.status_code == 200

    get_res = api_client.get(f"/budgets/{b_id}")
    assert get_res.status_code == 404


# 10. INCOME CATEGORY REJECTION FOR BUDGET
def test_budget_rejects_income_category(api_client):
    salary_cat = next(c for c in api_client.get("/categories?type=income").json() if c["name"] == "Salary")
    res = api_client.post("/budgets", json={
        "category_id": salary_cat["id"],
        "monthly_limit": 1000.00,
        "month": 10,
        "year": 2026,
    })
    assert res.status_code == 422
    assert "Budgets can only be assigned to expense categories" in res.json()["detail"]


# 11. DUPLICATE MONTHLY BUDGET PREVENTION
def test_duplicate_monthly_budget_prevention(api_client):
    cats = api_client.get("/categories?type=expense").json()
    cat_id = cats[0]["id"]

    api_client.post("/budgets", json={"category_id": cat_id, "monthly_limit": 200.00, "month": 8, "year": 2026})
    dup_res = api_client.post("/budgets", json={"category_id": cat_id, "monthly_limit": 300.00, "month": 8, "year": 2026})
    assert dup_res.status_code == 422
    assert "already exists" in dup_res.json()["detail"]


# 12-15. BUDGET CALCULATIONS: SPENT, REMAINING, UTILIZATION %, OVER-BUDGET
def test_budget_calculations_and_over_budget_detection(api_client):
    cats = api_client.get("/categories?type=expense").json()
    food_cat = next(c for c in cats if "Food" in c["name"])

    # Create budget of 200.00 for October 2026
    budget = api_client.post("/budgets", json={
        "category_id": food_cat["id"],
        "monthly_limit": 200.00,
        "month": 10,
        "year": 2026,
    }).json()
    b_id = budget["id"]

    # Add transaction 1: 50.00
    api_client.post("/transactions", json={
        "amount": 50.00,
        "type": "expense",
        "description": "Groceries 1",
        "category_id": food_cat["id"],
        "date": "2026-10-05",
    })

    # Check metrics: 50 spent, 150 remaining, 25% used, not over budget
    b_state1 = api_client.get(f"/budgets/{b_id}").json()
    assert b_state1["spent"] == "50.00"
    assert b_state1["remaining"] == "150.00"
    assert b_state1["utilization_percentage"] == 25.0
    assert b_state1["is_over_budget"] is False

    # Add transaction 2: 180.00 (Total spent now: 230.00 > 200.00)
    api_client.post("/transactions", json={
        "amount": 180.00,
        "type": "expense",
        "description": "Groceries 2 (big market)",
        "category_id": food_cat["id"],
        "date": "2026-10-20",
    })

    # Check metrics: 230 spent, -30 remaining, 115% used, OVER BUDGET
    b_state2 = api_client.get(f"/budgets/{b_id}").json()
    assert b_state2["spent"] == "230.00"
    assert b_state2["remaining"] == "-30.00"
    assert b_state2["utilization_percentage"] == 115.0
    assert b_state2["is_over_budget"] is True


# 16. TRANSACTIONS FROM DIFFERENT MONTHS & ISOLATION
def test_transactions_from_different_months_do_not_affect_budget(api_client):
    cats = api_client.get("/categories?type=expense").json()
    transport_cat = next(c for c in cats if "Transport" in c["name"])

    # Budget for Transport in October 2026 (Month 10)
    budget_oct = api_client.post("/budgets", json={
        "category_id": transport_cat["id"],
        "monthly_limit": 100.00,
        "month": 10,
        "year": 2026,
    }).json()

    # Transaction in September 2026 (Month 9) - should NOT count
    api_client.post("/transactions", json={
        "amount": 40.00,
        "type": "expense",
        "description": "September train",
        "category_id": transport_cat["id"],
        "date": "2026-09-28",
    })

    # Transaction in November 2026 (Month 11) - should NOT count
    api_client.post("/transactions", json={
        "amount": 35.00,
        "type": "expense",
        "description": "November bus",
        "category_id": transport_cat["id"],
        "date": "2026-11-02",
    })

    # Income transaction in October - should NOT count toward expense budget
    api_client.post("/transactions", json={
        "amount": 500.00,
        "type": "income",
        "description": "Reimbursement",
        "category_id": transport_cat["id"],
        "date": "2026-10-15",
    })

    # Verify October budget spending remains 0.00
    res = api_client.get(f"/budgets/{budget_oct['id']}").json()
    assert res["spent"] == "0.00"
    assert res["remaining"] == "100.00"
    assert res["utilization_percentage"] == 0.0
    assert res["is_over_budget"] is False


# 17. REAL MYSQL INTEGRATION TEST FOR CATEGORIES AND BUDGETS
def test_mysql_live_categories_and_budgets():
    """Verifies category and budget API endpoints against real live MySQL instance."""
    with TestClient(app) as client:
        authenticate_test_client(client)
        # 1. Create unique custom category in MySQL
        cat_res = client.post("/categories", json={"name": "Live MySQL Workshop", "type": "expense"})
        assert cat_res.status_code == 201
        cat_id = cat_res.json()["id"]

        # 2. Create budget for this category
        b_res = client.post("/budgets", json={
            "category_id": cat_id,
            "monthly_limit": 300.00,
            "month": 6,
            "year": 2026,
        })
        assert b_res.status_code == 201
        b_id = b_res.json()["id"]

        # 3. Add expense in MySQL
        tx_res = client.post("/transactions", json={
            "amount": 75.00,
            "type": "expense",
            "description": "Tools purchase",
            "category_id": cat_id,
            "date": "2026-06-15",
        })
        assert tx_res.status_code == 201
        tx_id = tx_res.json()["id"]

        # 4. Check budget calculation in MySQL
        b_calc = client.get(f"/budgets/{b_id}").json()
        assert b_calc["spent"] == "75.00"
        assert b_calc["remaining"] == "225.00"
        assert b_calc["utilization_percentage"] == 25.0
        assert b_calc["is_over_budget"] is False

        # Clean up
        client.delete(f"/transactions/{tx_id}")
        client.delete(f"/budgets/{b_id}")
        client.delete(f"/categories/{cat_id}")
