"""Authenticated fixtures for the original single-workspace regression suite."""
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker as sqlalchemy_sessionmaker
from backend.models.user import User
from backend.database.connection import engine
import bcrypt

PASSWORD = "Legacy-test-password"
PASSWORD_HASH = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()


class OwnedTestSession(Session):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.info.update(user_id=1, is_admin=False)
        if not self.get(User, 1):
            self.add(User(id=1, email="legacy-test@example.com", hashed_password=PASSWORD_HASH,
                          full_name="Regression Test", is_active=True, role="user"))
            self.commit()


def sessionmaker(*args, **kwargs):
    return sqlalchemy_sessionmaker(*args, class_=OwnedTestSession, **kwargs)


SessionLocal = sessionmaker(bind=engine, autoflush=False)


def authenticate_test_client(client: TestClient):
    client.post("/auth/register", json={"email": "legacy-test@example.com",
                "password": PASSWORD, "full_name": "Regression Test"})
    response = client.post("/auth/login", json={"email": "legacy-test@example.com", "password": PASSWORD})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
