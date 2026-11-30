from backend.tests.helpers import SessionLocal
"""Tests for database models, constraints, relationships, and idempotent seeding."""

from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import create_engine
from backend.tests.helpers import sessionmaker
from sqlalchemy.exc import IntegrityError

from backend.database.base import Base
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.models.budget import Budget
from backend.database.seed import seed_categories, STANDARD_CATEGORIES
from backend.core.config import Settings


@pytest.fixture(scope="function")
def test_db():
    """Provides a fresh, isolated in-memory SQLite database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    # Enable SQLite foreign key constraint enforcement
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON;")

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def test_idempotent_category_seeding(test_db):
    """Verifies that category seeding runs cleanly and never duplicates records."""
    # First seed run
    result1 = seed_categories(test_db)
    assert result1["created"] == len(STANDARD_CATEGORIES)
    assert result1["existing"] == 0
    assert test_db.query(Category).count() == len(STANDARD_CATEGORIES)

    # Second seed run (should be completely idempotent)
    result2 = seed_categories(test_db)
    assert result2["created"] == 0
    assert result2["existing"] == len(STANDARD_CATEGORIES)
    assert test_db.query(Category).count() == len(STANDARD_CATEGORIES)


def test_create_and_retrieve_transaction(test_db):
    """Verifies creating and querying transactions with DECIMAL(12, 2) amounts."""
    seed_categories(test_db)
    food_cat = test_db.query(Category).filter(Category.name == "Food & Groceries").first()
    assert food_cat is not None

    tx = Transaction(
        amount=Decimal("48.50"),
        type="expense",
        description="Weekly grocery market",
        date=date(2026, 10, 8),
        category_id=food_cat.id,
    )
    test_db.add(tx)
    test_db.commit()
    test_db.refresh(tx)

    assert tx.id is not None
    assert tx.amount == Decimal("48.50")
    assert tx.type == "expense"
    assert tx.description == "Weekly grocery market"
    assert tx.category.name == "Food & Groceries"
    assert tx in food_cat.transactions


def test_positive_amount_constraint(test_db):
    """Verifies that non-positive transaction amounts violate the check constraint."""
    seed_categories(test_db)
    food_cat = test_db.query(Category).filter(Category.name == "Food & Groceries").first()

    invalid_tx = Transaction(
        amount=Decimal("-10.00"),
        type="expense",
        description="Invalid negative amount",
        date=date(2026, 10, 8),
        category_id=food_cat.id,
    )
    test_db.add(invalid_tx)
    with pytest.raises(IntegrityError):
        test_db.commit()
    test_db.rollback()


def test_invalid_transaction_type_constraint(test_db):
    """Verifies that transaction types other than income/expense are rejected."""
    seed_categories(test_db)
    food_cat = test_db.query(Category).filter(Category.name == "Food & Groceries").first()

    invalid_tx = Transaction(
        amount=Decimal("15.00"),
        type="transfer",  # Invalid type
        description="Invalid type",
        date=date(2026, 10, 8),
        category_id=food_cat.id,
    )
    test_db.add(invalid_tx)
    with pytest.raises(IntegrityError):
        test_db.commit()
    test_db.rollback()


def test_budget_for_expense_category(test_db):
    """Verifies creating a valid budget for an expense category."""
    seed_categories(test_db)
    food_cat = test_db.query(Category).filter(Category.name == "Food & Groceries").first()

    budget = Budget(
        category=food_cat,
        monthly_limit=Decimal("500.00"),
        month=10,
        year=2026,
    )
    test_db.add(budget)
    test_db.commit()
    test_db.refresh(budget)

    assert budget.id is not None
    assert budget.monthly_limit == Decimal("500.00")
    assert budget.category.name == "Food & Groceries"
    assert budget in food_cat.budgets


def test_budget_rejected_for_income_category(test_db):
    """Verifies that assigning a budget to an income category raises ValueError."""
    seed_categories(test_db)
    salary_cat = test_db.query(Category).filter(Category.name == "Salary").first()
    assert salary_cat.type == "income"

    with pytest.raises(ValueError, match="Budgets can only be assigned to expense categories"):
        Budget(
            category=salary_cat,
            monthly_limit=Decimal("1000.00"),
            month=10,
            year=2026,
        )


def test_unique_budget_per_category_month_year(test_db):
    """Verifies that at most one budget can exist for the same category/month/year."""
    seed_categories(test_db)
    food_cat = test_db.query(Category).filter(Category.name == "Food & Groceries").first()

    budget1 = Budget(
        category=food_cat,
        monthly_limit=Decimal("400.00"),
        month=11,
        year=2026,
    )
    test_db.add(budget1)
    test_db.commit()

    # Attempt to create duplicate for the exact same category/month/year
    budget2 = Budget(
        category=food_cat,
        monthly_limit=Decimal("450.00"),
        month=11,
        year=2026,
    )
    test_db.add(budget2)
    with pytest.raises(IntegrityError):
        test_db.commit()
    test_db.rollback()


def test_production_sqlite_fallback_forbidden():
    """Verifies that USE_SQLITE_FALLBACK cannot be enabled in production."""
    with pytest.raises(ValueError, match="USE_SQLITE_FALLBACK cannot be enabled in a production environment"):
        Settings(
            ENVIRONMENT="production",
            USE_SQLITE_FALLBACK=True,
        )
