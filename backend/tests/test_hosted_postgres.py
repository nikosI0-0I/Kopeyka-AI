"""Run only against an explicitly configured disposable PostgreSQL test database."""
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session
from backend.main import app
from backend.database.connection import engine
from backend.models.user import User, UserSession
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.models.budget import Budget
from backend.models.calendar import CalendarEvent

pytestmark = pytest.mark.postgres
if engine.dialect.name != "postgresql":
    pytest.skip("PostgreSQL integration needs TEST_DATABASE_URL.", allow_module_level=True)


def test_postgres_account_rotation_and_workspace_isolation():
    users = []
    password = "Postgres-preview-test-42!"
    try:
        with TestClient(app) as client:
            headers = []
            pairs = []
            for _ in range(2):
                email = "pg-" + uuid4().hex + "@example.com"
                registered = client.post("/auth/register", json={
                    "email": email, "password": password, "full_name": "Preview integration",
                })
                assert registered.status_code == 201, registered.text
                users.append(registered.json()["id"])
                login = client.post("/auth/login", json={"email": email, "password": password})
                assert login.status_code == 200, login.text
                pairs.append(login.json())
                headers.append({"Authorization": "Bearer " + login.json()["access_token"]})
            categories = client.get("/categories", headers=headers[0]).json()
            assert len(categories) == 11
            category = next(row for row in categories if row["type"] == "expense")
            created = client.post("/transactions", headers=headers[0], json={
                "amount": "12.50", "type": "expense", "description": "Postgres test",
                "date": "2026-11-30", "category_id": category["id"],
            })
            assert created.status_code == 201, created.text
            assert created.json()["user_id"] == users[0]
            assert client.get("/transactions", headers=headers[1]).json() == []
            event = client.post("/calendar", headers=headers[0], json={
                "title": "Test bill", "amount": "20.00", "date": "2026-12-01",
                "notes": "", "is_paid": False,
            })
            assert event.status_code == 201, event.text
            assert client.get("/calendar", headers=headers[1]).json() == []
            refreshed = client.post("/auth/refresh", json={"refresh_token": pairs[0]["refresh_token"]})
            assert refreshed.status_code == 200, refreshed.text
            assert client.get("/users/me", headers=headers[0]).status_code == 401
            new_headers = {"Authorization": "Bearer " + refreshed.json()["access_token"]}
            assert client.get("/users/me", headers=new_headers).status_code == 200
    finally:
        # Only these randomly named test accounts, in the opt-in test database.
        if users:
            with Session(engine) as db:
                for model in (CalendarEvent, Budget, Transaction, Category, UserSession):
                    db.execute(delete(model).where(model.user_id.in_(users)))
                db.execute(delete(User).where(User.id.in_(users)))
                db.commit()
