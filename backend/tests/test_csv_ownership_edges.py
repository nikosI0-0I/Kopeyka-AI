"""Additional boundaries on import staging and admin ownership."""
from backend.tests.test_multi_user import system, account, transaction  # noqa: F401


def test_configured_csv_row_limit_is_enforced(system, monkeypatch):
    from backend.core.config import settings
    client, _ = system
    _, _, headers = account(client)
    monkeypatch.setattr(settings, "MAX_CSV_IMPORT_ROWS", 1)
    csv = "date,amount,description,category,type\n2026-11-20,5,First,Food & Groceries,expense\n2026-11-21,6,Second,Food & Groceries,expense\n"
    response = client.post("/imports/csv/preview", headers=headers, files={"file": ("rows.csv", csv)})
    assert response.status_code == 400
    assert "row limit" in response.json()["detail"]
    assert client.get("/transactions", headers=headers).json() == []


def test_invalid_csv_can_be_rejected_without_consuming_preview(system):
    client, _ = system
    _, _, headers = account(client)
    csv = "date,amount,description,category,type\n2026-11-20,5,Valid,Food & Groceries,expense\nbad,6,Invalid,Food & Groceries,expense\n"
    preview = client.post("/imports/csv/preview", headers=headers, files={"file": ("rows.csv", csv)}).json()
    response = client.post("/imports/csv/confirm", headers=headers,
                           json={"import_id": preview["import_id"], "skip_invalid": False})
    assert response.status_code == 400
    assert client.get("/transactions", headers=headers).json() == []
    retry = client.post("/imports/csv/confirm", headers=headers,
                        json={"import_id": preview["import_id"], "skip_invalid": True})
    assert retry.json()["imported_count"] == 1


def test_admin_preview_cannot_cross_selected_workspaces(system):
    from backend.models.user import User
    client, factory = system
    admin, _, headers = account(client, "admin@example.com")
    owner, _, _ = account(client)
    with factory() as db:
        db.get(User, admin["id"]).role = "admin"
        db.commit()
    scoped = {**headers, "X-Workspace-User": str(owner["id"])}
    csv = "date,amount,description,category,type\n2026-11-20,5,Scoped import,Food & Groceries,expense\n"
    preview = client.post("/imports/csv/preview", headers=scoped, files={"file": ("rows.csv", csv)}).json()
    assert client.get("/imports/" + preview["import_id"], headers=headers).status_code == 404
    assert client.post("/imports/csv/confirm", headers=headers, json={"import_id": preview["import_id"]}).status_code == 404
    assert client.post("/imports/csv/confirm", headers=scoped, json={"import_id": preview["import_id"]}).json()["imported_count"] == 1
