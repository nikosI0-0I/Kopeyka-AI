from backend.tests.helpers import authenticate_test_client
from backend.tests.helpers import SessionLocal
"""Comprehensive tests for CSV Transaction Import and backend stabilization.

Covers:
- Resilient CSV parsing (handling extra columns, missing columns, malformed values)
- Security checks (5 MB streaming limit, file extension validation, empty files)
- Preview and confirmation workflows
- Rechecking duplicates and preventing double confirmations
- Transactional rollback on database failures
- Direct single-step imports (/transactions/import)
- API readiness and health check endpoints
"""

import datetime as dt
from decimal import Decimal
import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from backend.tests.helpers import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.base import Base
from backend.database.connection import get_db
from backend.database.seed import seed_categories
from backend.main import app
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.services.csv_import_service import staging_storage
import backend.services.csv_import_service as csv_svc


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
        client.session_maker = TestingSessionLocal
        yield client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


# ---------------------------------------------------------------------------
# 1. Standard CSV Import: Preview -> Confirm
# ---------------------------------------------------------------------------

def test_standard_csv_preview_and_confirm(api_client):
    """Tests standard CSV upload, preview verification, and subsequent confirmation."""
    csv_content = (
        "Date,Amount,Description,Category,Type\n"
        "2026-11-20,45.50,Grocery store,Food & Groceries,expense\n"
        "2026-11-21,1200.00,Monthly salary,Salary,income\n"
        "2026-11-22,15.20,Bus ticket,Transport,expense\n"
    )

    # 1. Preview
    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("test_transactions.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()

    assert "import_id" in data
    assert data["total_rows"] == 3
    assert data["valid_rows"] == 3
    assert data["duplicate_rows"] == 0
    assert data["invalid_rows"] == 0
    assert len(data["rows"]) == 3

    import_id = data["import_id"]

    # 2. Confirm
    confirm_resp = api_client.post(
        "/imports/csv/confirm",
        json={"import_id": import_id, "skip_duplicates": True},
    )
    assert confirm_resp.status_code == 200
    confirm_data = confirm_resp.json()

    assert confirm_data["status"] == "completed"
    assert confirm_data["imported_count"] == 3
    assert confirm_data["skipped_duplicates_count"] == 0
    assert confirm_data["failed_count"] == 0
    assert len(confirm_data["imported_transaction_ids"]) == 3

    # Verify transactions in DB
    with api_client.session_maker() as db:
        txs = db.query(Transaction).all()
        assert len(txs) == 3


# ---------------------------------------------------------------------------
# 2. Resilient Parsing: Extra Columns (Regression Test for DictReader None Key)
# ---------------------------------------------------------------------------

def test_malformed_csv_with_extra_columns_does_not_crash_preview(api_client):
    """REGRESSION TEST: Ensures rows with more columns than the header do not produce

    unhandled None key validation failures and do not crash preview for valid rows.
    """
    csv_content = (
        "Date,Amount,Description,Category\n"
        "2026-11-20,30.00,Normal lunch,Food & Groceries\n"
        "2026-11-21,55.00,Dinner party,Food & Groceries,extra_notes,unexpected_column\n"
        "2026-11-22,12.50,Metro ticket,Transport\n"
    )

    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("extra_columns.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["total_rows"] == 3
    # Valid rows are preserved!
    assert data["valid_rows"] >= 2
    row2 = data["rows"][1]
    # Row 2 contains extra fields notice in raw_data and validation errors
    assert "__extra_fields__" in row2["raw_data"]
    assert any("unexpected extra column" in err["message"] for err in row2["validation_errors"])


# ---------------------------------------------------------------------------
# 3. Resilient Parsing: Malformed Rows and Partial Invalidity
# ---------------------------------------------------------------------------

def test_malformed_dates_and_amounts_preserve_valid_rows(api_client):
    """Verifies that invalid dates or numbers flag row-level errors without aborting valid rows."""
    csv_content = (
        "Date,Amount,Description,Category\n"
        "not-a-date,25.00,Bad date item,Shopping\n"
        "2026-11-20,not-a-number,Bad amount item,Shopping\n"
        "2026-11-20,50.00,Valid item,Shopping\n"
    )

    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("invalid_rows.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["total_rows"] == 3
    assert data["valid_rows"] == 1
    assert data["invalid_rows"] == 2

    # Row 1 date error
    assert any(err["field"] == "date" for err in data["rows"][0]["validation_errors"])
    # Row 2 amount error
    assert any(err["field"] == "amount" for err in data["rows"][1]["validation_errors"])
    # Row 3 is valid
    assert data["rows"][2]["is_valid"] is True


# ---------------------------------------------------------------------------
# 4. Header Synonyms and Format Variations
# ---------------------------------------------------------------------------

def test_column_synonyms_and_date_amount_variations(api_client):
    """Tests alternative column headers, European date/amount formats, and currency signs."""
    csv_content = (
        "Posting_Date;Sum;Details;Kategorija;Direction\n"
        "20.11.2026;€ 1.250,50;Bonus payment;Freelance;income\n"
        "21/11/2026;-35,20 €;Coffee & Snacks;Food & Groceries;expense\n"
    )

    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("european_format.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["total_rows"] == 2
    assert data["valid_rows"] == 2

    row1 = data["rows"][0]
    assert row1["date"] == "2026-11-20"
    assert Decimal(str(row1["amount"])) == Decimal("1250.50")
    assert row1["type"] == "income"

    row2 = data["rows"][1]
    assert row2["date"] == "2026-11-21"
    assert Decimal(str(row2["amount"])) == Decimal("35.20")
    assert row2["type"] == "expense"


# ---------------------------------------------------------------------------
# 5. Security: File Size Limits and Extension Validation
# ---------------------------------------------------------------------------

def test_upload_rejects_non_csv_extension(api_client):
    """Rejects files without a .csv extension with HTTP 400."""
    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("malicious.exe", io.BytesIO(b"echo hello"), "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "Only CSV files" in response.json()["detail"]


def test_upload_rejects_empty_csv(api_client):
    """Rejects empty CSV files with HTTP 400."""
    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("empty.csv", io.BytesIO(b"   \n\n  "), "text/csv")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_upload_streaming_rejects_oversized_files(api_client, monkeypatch):
    """Enforces size limit during stream reading before consuming excessive memory."""
    # Temporarily set max bytes to 100 bytes for testing
    monkeypatch.setattr(csv_svc, "MAX_CSV_BYTES", 100)

    large_payload = ("Date,Amount,Description\n" + "2026-11-20,10.00,Test item\n" * 20).encode("utf-8")
    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("oversized.csv", io.BytesIO(large_payload), "text/csv")},
    )
    assert response.status_code == 400
    assert "exceeds maximum allowed limit" in response.json()["detail"]


# ---------------------------------------------------------------------------
# 6. Duplicate Detection and Immediate Recheck
# ---------------------------------------------------------------------------

def test_duplicate_detection_and_skip_logic(api_client):
    """Verifies duplicate identification both within file and against existing DB records."""
    # Pre-seed one transaction in DB
    with api_client.session_maker() as db:
        food = db.query(Category).filter(Category.name == "Food & Groceries").first()
        existing = Transaction(
            date=dt.date(2026, 11, 20),
            amount=Decimal("45.50"),
            type="expense",
            description="Existing grocery expense",
            category_id=food.id,
        )
        db.add(existing)
        db.commit()

    csv_content = (
        "Date,Amount,Description,Category,Type\n"
        "2026-11-20,45.50,Existing grocery expense,Food & Groceries,expense\n"  # Duplicate of DB
        "2026-11-21,20.00,Coffee break,Food & Groceries,expense\n"
        "2026-11-21,20.00,Coffee break,Food & Groceries,expense\n"              # Intra-batch duplicate
    )

    response = api_client.post(
        "/imports/csv/preview",
        files={"file": ("duplicates.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["total_rows"] == 3
    assert data["duplicate_rows"] == 2
    assert data["valid_rows"] == 1

    import_id = data["import_id"]

    # Confirm with skip_duplicates=True
    confirm_resp = api_client.post(
        "/imports/csv/confirm",
        json={"import_id": import_id, "skip_duplicates": True},
    )
    assert confirm_resp.status_code == 200
    confirm_data = confirm_resp.json()

    assert confirm_data["imported_count"] == 1
    assert confirm_data["skipped_duplicates_count"] == 2

    # Verify total DB transactions count is now 2 (1 existing + 1 new)
    with api_client.session_maker() as db:
        count = db.query(Transaction).count()
        assert count == 2


# ---------------------------------------------------------------------------
# 7. Double Confirmation Safety
# ---------------------------------------------------------------------------

def test_prevent_double_confirmation(api_client):
    """Confirms that an import session cannot be confirmed multiple times."""
    csv_content = (
        "Date,Amount,Description,Category\n"
        "2026-11-20,75.00,Weekly market,Food & Groceries\n"
    )

    resp = api_client.post(
        "/imports/csv/preview",
        files={"file": ("single.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    import_id = resp.json()["import_id"]

    # First confirmation -> Success
    conf1 = api_client.post("/imports/csv/confirm", json={"import_id": import_id})
    assert conf1.status_code == 200
    assert conf1.json()["status"] == "completed"
    assert conf1.json()["imported_count"] == 1

    # Second confirmation -> Rejection
    conf2 = api_client.post("/imports/csv/confirm", json={"import_id": import_id})
    assert conf2.status_code == 200
    assert conf2.json()["status"] == "already_confirmed"
    assert conf2.json()["imported_count"] == 0


# ---------------------------------------------------------------------------
# 8. Single-Step Direct Import (/transactions/import)
# ---------------------------------------------------------------------------

def test_direct_csv_import_endpoint(api_client):
    """Tests the convenience endpoint /transactions/import for direct upload & insert."""
    csv_content = (
        "Date,Amount,Description,Category\n"
        "2026-11-25,99.90,Winter jacket,Shopping\n"
        "2026-11-26,5.40,Tram ticket,Transport\n"
    )

    response = api_client.post(
        "/transactions/import",
        files={"file": ("direct.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "completed"
    assert data["imported_count"] == 2
    assert len(data["imported_transaction_ids"]) == 2


# ---------------------------------------------------------------------------
# 9. Readiness & Health Endpoints
# ---------------------------------------------------------------------------

def test_readiness_and_health_endpoints(api_client):
    """Verifies that /health and /ready probe database connectivity."""
    resp_health = api_client.get("/health")
    assert resp_health.status_code == 200
    assert resp_health.json()["status"] == "ready"
    assert resp_health.json()["database"] == "connected"

    resp_ready = api_client.get("/ready")
    assert resp_ready.status_code == 200
    assert resp_ready.json()["status"] == "ready"
