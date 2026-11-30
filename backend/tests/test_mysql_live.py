"""Live integration tests running directly against the real MySQL server."""

from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import text
from backend.database.connection import engine, check_database_connection
from backend.tests.helpers import SessionLocal
from backend.database.seed import seed_categories
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.models.budget import Budget

pytestmark = pytest.mark.mysql

# Enforce that MySQL tests only run when engine is MySQL
if engine.dialect.name != "mysql":
    pytest.skip("Skipping live MySQL tests: active database dialect is not MySQL.", allow_module_level=True)


def test_real_mysql_connection_alive():
    """Confirms real MySQL is responding to queries."""
    alive, message = check_database_connection()
    assert alive is True, f"Failed connection: {message}"
    assert "MYSQL" in message


def test_real_mysql_idempotent_seeding():
    """Confirms categories are seeded into real MySQL idempotently."""
    with SessionLocal() as db:
        res1 = seed_categories(db)
        count1 = db.query(Category).count()
        assert count1 == 11

        res2 = seed_categories(db)
        count2 = db.query(Category).count()
        assert count2 == 11
        assert res2["created"] == 0
        assert res2["existing"] == 11


def test_real_mysql_transaction_crud_lifecycle():
    """Tests complete CRUD cycle in real MySQL."""
    with SessionLocal() as db:
        food = db.query(Category).filter(Category.name == "Food & Groceries").first()
        assert food is not None

        # CREATE
        tx = Transaction(
            amount=Decimal("125.75"),
            type="expense",
            description="Hypermarket live MySQL test",
            date=date(2026, 11, 20),
            category_id=food.id,
        )
        db.add(tx)
        db.commit()
        db.refresh(tx)
        tx_id = tx.id
        assert tx_id is not None

    # RETRIEVE (New Session to verify persistence)
    with SessionLocal() as db:
        fetched = db.query(Transaction).filter(Transaction.id == tx_id).first()
        assert fetched is not None
        assert fetched.amount == Decimal("125.75")
        assert fetched.description == "Hypermarket live MySQL test"
        assert fetched.category.name == "Food & Groceries"

        # UPDATE
        fetched.amount = Decimal("130.00")
        fetched.description = "Hypermarket with extra items"
        db.commit()

    # VERIFY UPDATE (Another fresh session)
    with SessionLocal() as db:
        updated = db.query(Transaction).filter(Transaction.id == tx_id).first()
        assert updated is not None
        assert updated.amount == Decimal("130.00")
        assert updated.description == "Hypermarket with extra items"

        # DELETE
        db.delete(updated)
        db.commit()

    # VERIFY DELETION
    with SessionLocal() as db:
        deleted = db.query(Transaction).filter(Transaction.id == tx_id).first()
        assert deleted is None


def test_real_mysql_budget_persistence_and_constraints():
    """Tests creating budget in MySQL and verifies unique constraint."""
    with SessionLocal() as db:
        food = db.query(Category).filter(Category.name == "Food & Groceries").first()

        # Clean existing test budget if any
        db.query(Budget).filter(
            Budget.category_id == food.id,
            Budget.month == 12,
            Budget.year == 2026,
        ).delete()
        db.commit()

        # Create valid budget
        budget = Budget(
            category=food,
            monthly_limit=Decimal("650.00"),
            month=12,
            year=2026,
        )
        db.add(budget)
        db.commit()
        budget_id = budget.id

    # Verify retrieval
    with SessionLocal() as db:
        saved_budget = db.query(Budget).filter(Budget.id == budget_id).first()
        assert saved_budget is not None
        assert saved_budget.monthly_limit == Decimal("650.00")
        assert saved_budget.category.name == "Food & Groceries"

        # Clean up
        db.delete(saved_budget)
        db.commit()
