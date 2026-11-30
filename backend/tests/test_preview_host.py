"""Preview packaging must retain API auth, deep links and static-file boundaries."""
from fastapi.testclient import TestClient
from backend.preview import create_preview_app
from backend.core.config import Settings
import pytest


@pytest.fixture
def preview(tmp_path):
    (tmp_path / "index.html").write_text("<html>Preview app</html>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('preview')", encoding="utf-8")
    with TestClient(create_preview_app(tmp_path)) as client:
        yield client


def test_preview_routes_do_not_swallow_api_or_private_files(preview):
    for path in ("/", "/login", "/register", "/dashboard", "/transactions", "/calendar", "/admin"):
        response = preview.get(path)
        assert response.status_code == 200 and "Preview app" in response.text
        assert response.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert preview.get("/api/transactions").status_code == 401
    assert preview.get("/api/does-not-exist").status_code == 404
    assert preview.get("/backend/.env").status_code == 404
    assert preview.get("/assets/missing.js").status_code == 404
    assert preview.get("/assets/app.js").headers["cache-control"].endswith("immutable")
    assert "Disallow: /" in preview.get("/robots.txt").text


def test_preview_auth_has_bounded_rate_limit(preview, monkeypatch):
    import backend.preview as host
    clock = [100.0]
    monkeypatch.setattr(host, "monotonic", lambda: clock[0])
    # Invalid input exercises the limiter without spending time on password hashing.
    for _ in range(30):
        assert preview.post("/api/auth/login", json={}).status_code == 422
    response = preview.post("/api/auth/login", json={})
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    assert preview.get("/login").status_code == 200
    clock[0] += 61
    assert preview.post("/api/auth/login", json={}).status_code == 422


@pytest.mark.parametrize("scheme", ["postgresql", "postgres"])
def test_render_database_url_selects_installed_driver(scheme):
    url = scheme + "://preview:s%40fe@db.example:5432/preview"
    settings = Settings(_env_file=None, DATABASE_URL=url)
    assert settings.get_database_url() == "postgresql+psycopg://preview:s%40fe@db.example:5432/preview"


def test_preview_swagger_knows_api_mount(preview):
    schema = preview.get("/api/openapi.json").json()
    assert {"url": "/api"} in schema["servers"]
    assert "/auth/login" in schema["paths"]
