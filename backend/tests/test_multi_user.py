"""End-to-end security regressions using actual JWTs and independent accounts."""
from datetime import timedelta
from decimal import Decimal
import pytest
import bcrypt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.main import app
from backend.database.base import Base
from backend.database.connection import get_db
from backend.models.user import User, UserSession
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.core.security import decode_token, encode_token

PASSWORD = "Correct-horse-42"


@pytest.fixture
def system(monkeypatch):
    original = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda rounds=12: original(rounds=4))
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    def override():
        with factory() as db:
            try:
                yield db
            except Exception:
                db.rollback()
                raise
    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client, factory
    app.dependency_overrides.clear()
    engine.dispose()


def account(client, email="alice@example.com"):
    response = client.post("/auth/register", json={"email": email, "password": PASSWORD, "full_name": email.split("@")[0]})
    assert response.status_code == 201, response.text
    pair = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert pair.status_code == 200, pair.text
    return response.json(), pair.json(), {"Authorization": "Bearer " + pair.json()["access_token"]}


def transaction(client, headers, amount="12.50"):
    categories = client.get("/categories", headers=headers).json()
    category = next(c for c in categories if c["type"] == "expense")
    response = client.post("/transactions", headers=headers, json={
        "amount": amount, "type": "expense", "description": "Private groceries",
        "date": "2026-11-20", "category_id": category["id"],
    })
    assert response.status_code == 201, response.text
    return response.json(), category


def test_registration_login_profile_hash_and_starter_categories(system):
    client, factory = system
    profile, pair, headers = account(client, "Alice@example.com")
    assert profile["email"] == "alice@example.com"
    assert profile["role"] == "user" and "hashed_password" not in profile
    assert len(client.get("/categories", headers=headers).json()) == 11
    assert client.get("/users/me", headers=headers).json() == profile
    assert decode_token(pair["access_token"], "access")["sub"] == str(profile["id"])
    with factory() as db:
        user = db.get(User, profile["id"])
        assert user.hashed_password != PASSWORD
        assert bcrypt.checkpw(PASSWORD.encode(), user.hashed_password.encode())
        session = db.query(UserSession).one()
        assert pair["access_token"] != session.access_token_hash
        assert pair["refresh_token"] != session.refresh_token_hash
    duplicate = client.post("/auth/register", json={"email": "ALICE@example.com", "password": PASSWORD, "full_name": "Alice"})
    assert duplicate.status_code == 409


@pytest.mark.parametrize("changes", [
    {"email": "bad-email"}, {"password": "short"}, {"password": "é" * 40},
    {"full_name": " "}, {"role": "admin"}, {"is_active": False},
])
def test_registration_rejects_invalid_and_privileged_fields(system, changes):
    client, _ = system
    data = {"email": "a@example.com", "password": PASSWORD, "full_name": "Alice"}
    data.update(changes)
    assert client.post("/auth/register", json=data).status_code == 422


@pytest.mark.parametrize("method,path", [
    ("GET", "/transactions"), ("POST", "/transactions"), ("GET", "/categories"),
    ("GET", "/budgets"), ("GET", "/analytics/overview"), ("GET", "/calendar"),
    ("GET", "/users/me"), ("GET", "/admin/users"), ("POST", "/ai/chat"),
    ("POST", "/assistant/chat"), ("POST", "/imports/csv/preview"),
    ("POST", "/imports/csv/confirm"), ("POST", "/transactions/import"), ("GET", "/imports/unknown"),
])
def test_business_endpoints_require_authentication(system, method, path):
    client, _ = system
    assert client.request(method, path).status_code == 401


def test_wrong_password_expired_tampered_and_wrong_token_type(system):
    client, _ = system
    profile, pair, headers = account(client)
    assert client.post("/auth/login", json={"email": profile["email"], "password": "wrong"}).status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer " + pair["refresh_token"]}).status_code == 401
    assert client.get("/users/me", headers={"Authorization": headers["Authorization"] + "x"}).status_code == 401
    claims = decode_token(pair["access_token"], "access")
    expired = encode_token(profile["id"], claims["sid"], "access", timedelta(seconds=-1))
    assert client.get("/users/me", headers={"Authorization": "Bearer " + expired}).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": pair["access_token"]}).status_code == 401


def test_refresh_rotates_both_tokens_and_logout_revokes_session(system):
    client, _ = system
    _, pair, headers = account(client)
    refreshed = client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refreshed.status_code == 200
    new = refreshed.json()
    assert new["access_token"] != pair["access_token"]
    assert new["refresh_token"] != pair["refresh_token"]
    assert client.get("/users/me", headers=headers).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401
    new_headers = {"Authorization": "Bearer " + new["access_token"]}
    assert client.get("/users/me", headers=new_headers).status_code == 200
    assert client.post("/auth/logout", json={"refresh_token": new["refresh_token"]}).status_code == 204
    assert client.get("/users/me", headers=new_headers).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 401


def test_logout_with_bearer_and_sessions_are_independent(system):
    client, _ = system
    profile, _, headers = account(client)
    other = client.post("/auth/login", json={"email": profile["email"], "password": PASSWORD}).json()
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/users/me", headers=headers).status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer " + other["access_token"]}).status_code == 200


def test_transactions_categories_budgets_and_aggregates_are_isolated(system):
    client, factory = system
    alice, _, a = account(client)
    bob, _, b = account(client, "bob@example.com")
    tx, cat = transaction(client, a)
    assert client.get("/transactions", headers=b).json() == []
    for method in ("GET", "PUT", "DELETE"):
        kwargs = {"json": {"description": "stolen"}} if method == "PUT" else {}
        assert client.request(method, "/transactions/" + str(tx["id"]), headers=b, **kwargs).status_code == 404
    assert client.get("/categories/" + str(cat["id"]), headers=b).status_code == 404
    attack = client.post("/transactions", headers=b, json={"amount": "5", "description": "cross tenant",
        "date": "2026-11-20", "type": "expense", "category_id": cat["id"], "user_id": alice["id"]})
    assert attack.status_code in (400, 422)
    budget = client.post("/budgets", headers=a, json={"category_id": cat["id"], "monthly_limit": "100", "month": 11, "year": 2026})
    assert budget.status_code == 201
    assert client.get("/budgets", headers=b).json() == []
    assert client.get("/budgets/" + str(budget.json()["id"]), headers=b).status_code == 404
    assert client.get("/analytics/overview", headers=b).json()["total_expenses"] == "0.00"
    assert client.get("/analytics/overview", headers=a).json()["total_expenses"] == "12.50"
    assert client.get("/analytics/category-breakdown", headers=b).json()["categories"] == []
    assert client.get("/analytics/monthly-summary?month=11&year=2026", headers=b).json()["expenses"] == "0.00"
    assert client.get("/analytics/top-expenses", headers=b).json()["expenses"] == []
    assert client.get("/transactions", headers={**b, "X-Workspace-User": str(alice["id"])}).status_code == 403
    with factory() as db:
        db.info.update(user_id=alice["id"])
        assert db.query(Transaction).one().user_id == alice["id"]
        assert len(db.query(Category).all()) == 11
    assert alice["id"] != bob["id"]


def test_csv_preview_status_confirmation_and_duplicates_are_owned(system):
    client, _ = system
    _, _, a = account(client)
    _, _, b = account(client, "bob@example.com")
    csv = "date,amount,description,category,type\n2026-11-20,15.50,Market,Food & Groceries,expense\n"
    preview = client.post("/imports/csv/preview", headers=a, files={"file": ("bank.csv", csv, "text/csv")})
    assert preview.status_code == 200
    iid = preview.json()["import_id"]
    assert client.get("/imports/" + iid, headers=b).status_code == 404
    assert client.post("/imports/csv/confirm", headers=b, json={"import_id": iid}).status_code == 404
    assert client.post("/imports/csv/confirm", headers=a, json={"import_id": iid}).json()["imported_count"] == 1
    assert client.post("/imports/csv/confirm", headers=a, json={"import_id": iid}).json()["imported_count"] == 0
    assert client.post("/transactions/import", headers=b, files={"file": ("bank.csv", csv)}).json()["imported_count"] == 1
    assert len(client.get("/transactions", headers=b).json()) == 1


def test_calendar_crud_and_owner_isolation(system):
    client, _ = system
    _, _, a = account(client)
    _, _, b = account(client, "bob@example.com")
    data = {"title": "Rent", "amount": "650.00", "date": "2026-12-01", "notes": "Home"}
    result = client.post("/calendar", headers=a, json=data)
    assert result.status_code == 201
    path = "/calendar/" + str(result.json()["id"])
    assert client.get("/calendar", headers=b).json() == []
    assert client.get(path, headers=b).status_code == 404
    assert client.put(path, headers=b, json=data).status_code == 404
    assert client.delete(path, headers=b).status_code == 404
    assert client.put(path, headers=a, json={**data, "is_paid": True}).json()["is_paid"]
    assert client.get("/analytics/overview", headers=a).json()["total_transactions"] == 0
    assert client.delete(path, headers=a).status_code == 204


def test_admin_management_and_immediate_disable_revocation(system):
    client, factory = system
    admin, _, a = account(client, "admin@example.com")
    user, pair, b = account(client)
    assert client.get("/admin/users", headers=a).status_code == 403
    with factory() as db:
        db.get(User, admin["id"]).role = "admin"
        db.commit()
    tx, _ = transaction(client, b)
    assert client.get("/admin/users", headers=a).status_code == 200
    assert client.get("/transactions/" + str(tx["id"]), headers=a).status_code == 200
    assert client.put("/transactions/" + str(tx["id"]), headers=a, json={"description": "Admin correction"}).status_code == 200
    assert client.get("/transactions", headers={**a, "X-Workspace-User": str(user["id"])}).json()[0]["description"] == "Admin correction"
    assert client.patch("/admin/users/" + str(admin["id"]), headers=a, json={"is_active": False}).status_code == 400
    assert client.patch("/admin/users/" + str(user["id"]), headers=b, json={"role": "admin"}).status_code == 403
    assert client.patch("/admin/users/" + str(user["id"]), headers=a, json={"is_active": False}).status_code == 200
    assert client.get("/users/me", headers=b).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401
    assert client.post("/auth/login", json={"email": user["email"], "password": PASSWORD}).status_code == 401


def test_ai_context_contains_only_callers_finances(system, monkeypatch):
    from backend.core.llm_client import LLMClient
    client, _ = system
    _, _, a = account(client)
    _, _, b = account(client, "bob@example.com")
    transaction(client, a, "9876.54")
    captured = []
    def generate(self, user_prompt, system_instruction):
        captured.append(user_prompt + system_instruction)
        return "No expenses recorded."
    monkeypatch.setattr(LLMClient, "generate", generate)
    result = client.post("/ai/chat", headers=b, json={"message": "Summarize my spending."})
    assert result.status_code == 200, result.text
    assert captured and "9876.54" not in captured[0]


def test_unscoped_sessions_cannot_read_or_write_financial_records(system):
    client, factory = system
    _, _, headers = account(client)
    transaction(client, headers)
    with factory() as db:
        assert db.query(Transaction).all() == []
        db.add(Category(name="Unowned", type="expense"))
        with pytest.raises(ValueError, match="authenticated owner"):
            db.commit()
