from backend.tests.helpers import authenticate_test_client
from backend.tests.helpers import SessionLocal
"""Automated test suite for Phase 3: Transaction CRUD API and business logic."""

from datetime import date, timedelta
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
from backend.models.transaction import Transaction


@pytest.fixture(scope="function")
def api_client():
    """Provides a TestClient with an isolated, in-memory SQLite database session."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with test_engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON;")

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    # Seed categories into test db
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


# 1. CREATE INCOME TRANSACTION
def test_create_income_transaction(api_client):
    payload = {
        "amount": 1850.00,
        "type": "income",
        "description": "Monthly software engineering salary",
        "date": "2026-10-07",
        "category": "Salary",
    }
    response = api_client.post("/transactions", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["amount"] == "1850.00"
    assert data["type"] == "income"
    assert data["description"] == "Monthly software engineering salary"
    assert data["category_name"] == "Salary"
    # Frontend convenience mappings
    assert data["name"] == "Monthly software engineering salary"
    assert data["signed_amount"] == 1850.00


# 2. CREATE EXPENSE TRANSACTION
def test_create_expense_transaction(api_client):
    payload = {
        "amount": 48.50,
        "type": "expense",
        "description": "Weekly grocery shopping",
        "date": "2026-10-08",
        "category": "Food & Groceries",
    }
    response = api_client.post("/transactions", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["amount"] == "48.50"
    assert data["type"] == "expense"
    assert data["category_name"] == "Food & Groceries"
    assert data["signed_amount"] == -48.50


# FRONTEND SIGNED AMOUNT COMPATIBILITY TEST
def test_create_transaction_from_legacy_frontend_format(api_client):
    """Verifies that client passing negative amount and 'name' is automatically adapted."""
    payload = {
        "name": "Coffee shop",
        "amount": -8.20,  # Negative number signifies expense
        "category": "Food & Groceries",
        "date": "2026-10-06",
    }
    response = api_client.post("/transactions", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["description"] == "Coffee shop"
    assert data["amount"] == "8.20"
    assert data["type"] == "expense"
    assert data["signed_amount"] == -8.20


# 3. RETRIEVE ALL TRANSACTIONS
def test_retrieve_all_transactions(api_client):
    # Create two transactions
    api_client.post("/transactions", json={"amount": 100, "type": "income", "description": "Gift", "category": "Other Income"})
    api_client.post("/transactions", json={"amount": 30, "type": "expense", "description": "Bus pass", "category": "Transport"})

    response = api_client.get("/transactions")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 2


# 4. RETRIEVE TRANSACTION BY ID
def test_retrieve_transaction_by_id(api_client):
    create_res = api_client.post(
        "/transactions",
        json={"amount": 25.00, "type": "expense", "description": "Internet bill", "category": "Utilities"},
    )
    tx_id = create_res.json()["id"]

    response = api_client.get(f"/transactions/{tx_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == tx_id
    assert data["description"] == "Internet bill"


# 5. UPDATE TRANSACTION
def test_update_transaction(api_client):
    create_res = api_client.post(
        "/transactions",
        json={"amount": 15.00, "type": "expense", "description": "Lunch sandwich", "category": "Food & Groceries"},
    )
    tx_id = create_res.json()["id"]

    update_payload = {
        "amount": 20.00,
        "description": "Lunch combo with drink and soup",
    }
    response = api_client.put(f"/transactions/{tx_id}", json=update_payload)
    assert response.status_code == 200
    updated_data = response.json()
    assert updated_data["amount"] == "20.00"
    assert updated_data["description"] == "Lunch combo with drink and soup"


# 6. DELETE TRANSACTION
def test_delete_transaction(api_client):
    create_res = api_client.post(
        "/transactions",
        json={"amount": 60.00, "type": "expense", "description": "Cinema tickets", "category": "Entertainment"},
    )
    tx_id = create_res.json()["id"]

    del_res = api_client.delete(f"/transactions/{tx_id}")
    assert del_res.status_code == 200
    assert "deleted successfully" in del_res.json()["message"]

    # Verify 404 on subsequent get
    get_res = api_client.get(f"/transactions/{tx_id}")
    assert get_res.status_code == 404


# 7. RETRIEVE NONEXISTENT TRANSACTION (404)
def test_retrieve_nonexistent_transaction(api_client):
    response = api_client.get("/transactions/999999")
    assert response.status_code == 404
    assert "was not found" in response.json()["detail"]


# 8. INVALID TRANSACTION AMOUNT (<= 0 -> 422)
def test_invalid_transaction_amount(api_client):
    payload = {
        "amount": 0.00,
        "type": "expense",
        "description": "Zero amount",
        "category": "Shopping",
    }
    response = api_client.post("/transactions", json=payload)
    assert response.status_code == 422


# 9. INVALID TRANSACTION TYPE (422)
def test_invalid_transaction_type(api_client):
    payload = {
        "amount": 50.00,
        "type": "transfer",  # Invalid
        "description": "Transfer",
        "category": "Shopping",
    }
    response = api_client.post("/transactions", json=payload)
    assert response.status_code == 422


# 10. NONEXISTENT CATEGORY REFERENCE (422)
def test_nonexistent_category_reference(api_client):
    payload = {
        "amount": 50.00,
        "type": "expense",
        "description": "Valid expense",
        "category_id": 999999,  # Nonexistent ID
    }
    response = api_client.post("/transactions", json=payload)
    assert response.status_code == 422
    assert "does not exist" in response.json()["detail"]


# 11. DATE FILTERING
def test_date_filtering(api_client):
    api_client.post("/transactions", json={"amount": 10, "type": "expense", "description": "Day 1", "date": "2026-10-01", "category": "Transport"})
    api_client.post("/transactions", json={"amount": 20, "type": "expense", "description": "Day 5", "date": "2026-10-05", "category": "Transport"})
    api_client.post("/transactions", json={"amount": 30, "type": "expense", "description": "Day 10", "date": "2026-10-10", "category": "Transport"})

    response = api_client.get("/transactions?start_date=2026-10-02&end_date=2026-10-08")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["description"] == "Day 5"


# 12. CATEGORY FILTERING
def test_category_filtering(api_client):
    # Food category has ID 1, Transport ID 2 in standard seeds
    api_client.post("/transactions", json={"amount": 12, "type": "expense", "description": "Apples", "category": "Food & Groceries"})
    api_client.post("/transactions", json={"amount": 4, "type": "expense", "description": "Tram", "category": "Transport"})

    # Get categories to find transport ID
    with SessionLocal() as db:
        transport_id = db.query(Category).filter(Category.name == "Transport").first().id

    response = api_client.get(f"/transactions?category_id={transport_id}")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["description"] == "Tram"


# 13. PAGINATION (LIMIT & OFFSET)
def test_pagination(api_client):
    for i in range(15):
        api_client.post("/transactions", json={"amount": 10 + i, "type": "expense", "description": f"Item {i}", "category": "Shopping"})

    # Fetch first 5
    res_page1 = api_client.get("/transactions?skip=0&limit=5")
    assert res_page1.status_code == 200
    assert len(res_page1.json()) == 5

    # Fetch next 5
    res_page2 = api_client.get("/transactions?skip=5&limit=5")
    assert res_page2.status_code == 200
    assert len(res_page2.json()) == 5

    # Confirm page 1 and page 2 contain distinct IDs
    ids_page1 = {item["id"] for item in res_page1.json()}
    ids_page2 = {item["id"] for item in res_page2.json()}
    assert ids_page1.isdisjoint(ids_page2)


# 14. REAL MYSQL PERSISTENCE VERIFICATION
def test_mysql_persistence_via_api():
    """Executes live API operations against the real MySQL server."""
    with TestClient(app) as client:
        authenticate_test_client(client)
        # Create transaction against real MySQL
        create_res = client.post(
            "/transactions",
            json={
                "amount": 250.00,
                "type": "expense",
                "description": "Live MySQL Router Integration Test",
                "category": "Entertainment",
                "date": "2026-11-20",
            },
        )
        assert create_res.status_code == 201
        tx_id = create_res.json()["id"]

        # Retrieve and verify it was committed to MySQL
        get_res = client.get(f"/transactions/{tx_id}")
        assert get_res.status_code == 200
        assert get_res.json()["description"] == "Live MySQL Router Integration Test"

        # Clean up
        del_res = client.delete(f"/transactions/{tx_id}")
        assert del_res.status_code == 200
