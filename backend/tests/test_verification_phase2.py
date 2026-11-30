"""Comprehensive verification tests for Phase 2:
- Budget validation when setting category_id directly
- Foreign key enforcement (RESTRICT, CASCADE)
- Transaction CRUD lifecycle
- Database session rollback on error
- Data persistence across engine restarts
- Alembic upgrade/downgrade lifecycle
- Security audit of .env and .gitignore
"""

import os
from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import create_engine, inspect, text
from backend.tests.helpers import sessionmaker
from sqlalchemy.exc import IntegrityError
from alembic.config import Config
from alembic import command

from backend.database.base import Base
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.models.budget import Budget
from backend.database.seed import seed_categories
from backend.core.config import settings


@pytest.fixture(scope="function")
def isolated_db():
    """Provides a fresh in-memory SQLite database with PRAGMA foreign_keys = ON."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON;")

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        yield session, engine
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# --- 1. BUDGET VALIDATION (Direct category_id check) ---

def test_budget_category_id_direct_assignment_blocks_income(isolated_db):
    """Verifies that setting category_id directly (without category object)

    cannot bypass the expense-only rule.
    """
    session, _ = isolated_db
    seed_categories(session)

    salary_cat = session.query(Category).filter(Category.name == "Salary").first()
    assert salary_cat.type == "income"

    # Assign category_id directly
    budget = Budget(
        category_id=salary_cat.id,
        monthly_limit=Decimal("800.00"),
        month=10,
        year=2026,
    )
    session.add(budget)

    with pytest.raises(ValueError, match="Budgets can only be assigned to expense categories"):
        session.commit()
    session.rollback()


def test_budget_category_id_nonexistent_raises_error(isolated_db):
    """Verifies that setting a nonexistent category_id raises a clear error."""
    session, _ = isolated_db
    budget = Budget(
        category_id=999999,
        monthly_limit=Decimal("200.00"),
        month=10,
        year=2026,
    )
    session.add(budget)
    with pytest.raises(ValueError, match="Category ID 999999 does not exist"):
        session.commit()
    session.rollback()


# --- 2. FOREIGN KEY ENFORCEMENT ---

def test_foreign_key_restrict_on_category_with_transactions(isolated_db):
    """Verifies that deleting a category with transactions is BLOCKED by RESTRICT."""
    session, _ = isolated_db
    seed_categories(session)
    food_cat = session.query(Category).filter(Category.name == "Food & Groceries").first()

    tx = Transaction(
        amount=Decimal("25.00"),
        type="expense",
        description="Lunch",
        date=date(2026, 10, 1),
        category_id=food_cat.id,
    )
    session.add(tx)
    session.commit()

    # Attempt to delete the category
    session.delete(food_cat)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_foreign_key_cascade_on_category_with_budgets(isolated_db):
    """Verifies that deleting a category CASCADE-deletes its associated budgets."""
    session, _ = isolated_db
    seed_categories(session)
    food_cat = session.query(Category).filter(Category.name == "Food & Groceries").first()

    budget = Budget(
        category=food_cat,
        monthly_limit=Decimal("350.00"),
        month=10,
        year=2026,
    )
    session.add(budget)
    session.commit()
    budget_id = budget.id

    # Delete category and verify budget is removed
    session.delete(food_cat)
    session.commit()

    found_budget = session.query(Budget).filter(Budget.id == budget_id).first()
    assert found_budget is None


def test_foreign_key_rejects_nonexistent_category_for_transaction(isolated_db):
    """Verifies that creating a transaction with nonexistent category_id fails."""
    session, _ = isolated_db
    tx = Transaction(
        amount=Decimal("50.00"),
        type="expense",
        description="Invalid category",
        date=date(2026, 10, 1),
        category_id=88888,
    )
    session.add(tx)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


# --- 3. TRANSACTION CRUD & PERSISTENCE ---

def test_transaction_crud_lifecycle(isolated_db):
    """Tests Create, Read, Update, Delete operations on transactions."""
    session, _ = isolated_db
    seed_categories(session)
    food_cat = session.query(Category).filter(Category.name == "Food & Groceries").first()

    # CREATE
    tx = Transaction(
        amount=Decimal("19.99"),
        type="expense",
        description="Sandwich and drink",
        date=date(2026, 10, 5),
        category_id=food_cat.id,
    )
    session.add(tx)
    session.commit()
    tx_id = tx.id
    assert tx_id is not None

    # READ
    read_tx = session.query(Transaction).filter(Transaction.id == tx_id).first()
    assert read_tx is not None
    assert read_tx.amount == Decimal("19.99")
    assert read_tx.description == "Sandwich and drink"

    # UPDATE
    read_tx.amount = Decimal("24.99")
    read_tx.description = "Sandwich, drink, and cookie"
    session.commit()

    updated_tx = session.query(Transaction).filter(Transaction.id == tx_id).first()
    assert updated_tx.amount == Decimal("24.99")
    assert updated_tx.description == "Sandwich, drink, and cookie"

    # DELETE
    session.delete(updated_tx)
    session.commit()

    deleted_tx = session.query(Transaction).filter(Transaction.id == tx_id).first()
    assert deleted_tx is None


def test_persistence_across_engine_restarts():
    """Verifies that records survive closing the session and restarting the engine."""
    db_file = "test_persistence_verification.db"
    if os.path.exists(db_file):
        os.remove(db_file)

    db_url = f"sqlite:///{db_file}"

    try:
        # Engine 1: Create table and record
        engine1 = create_engine(db_url)
        Base.metadata.create_all(bind=engine1)
        Session1 = sessionmaker(bind=engine1)
        with Session1() as s1:
            cat = Category(name="Test Expense", type="expense")
            s1.add(cat)
            s1.commit()
            tx = Transaction(
                amount=Decimal("99.50"),
                type="expense",
                description="Persistent record",
                date=date(2026, 10, 10),
                category_id=cat.id,
            )
            s1.add(tx)
            s1.commit()
            saved_id = tx.id
        engine1.dispose()

        # Engine 2: Reopen brand new engine to emulate restart
        engine2 = create_engine(db_url)
        Session2 = sessionmaker(bind=engine2)
        with Session2() as s2:
            reloaded_tx = s2.query(Transaction).filter(Transaction.id == saved_id).first()
            assert reloaded_tx is not None
            assert reloaded_tx.amount == Decimal("99.50")
            assert reloaded_tx.description == "Persistent record"
            assert reloaded_tx.category.name == "Test Expense"
        engine2.dispose()

    finally:
        if os.path.exists(db_file):
            os.remove(db_file)


# --- 4. DATABASE SESSION ROLLBACK BEHAVIOR ---

def test_database_rollback_on_failed_operation(isolated_db):
    """Verifies that an aborted operation leaves no uncommitted changes."""
    session, _ = isolated_db
    seed_categories(session)
    initial_tx_count = session.query(Transaction).count()

    try:
        # Add valid transaction
        tx1 = Transaction(
            amount=Decimal("50.00"),
            type="expense",
            description="Valid tx before error",
            date=date(2026, 10, 2),
            category_id=1,
        )
        session.add(tx1)

        # Add invalid transaction violating check constraint (negative amount)
        tx2 = Transaction(
            amount=Decimal("-50.00"),
            type="expense",
            description="Violating tx",
            date=date(2026, 10, 2),
            category_id=1,
        )
        session.add(tx2)

        session.commit()
    except Exception:
        session.rollback()

    # Verify that neither transaction was saved
    assert session.query(Transaction).count() == initial_tx_count


# --- 5. ALEMBIC MIGRATION LIFECYCLE ---

def test_alembic_upgrade_and_downgrade():
    """Verifies that alembic upgrade head, current, and downgrade -1 work properly."""
    test_alembic_db = "test_alembic_disposable.db"
    if os.path.exists(test_alembic_db):
        os.remove(test_alembic_db)

    test_url = f"sqlite:///{test_alembic_db}"
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", test_url)

    try:
        # 1. Upgrade to head
        command.upgrade(alembic_cfg, "head")

        # 2. Inspect created tables
        engine = create_engine(test_url)
        inspector = inspect(engine)
        table_names = inspector.get_table_names()
        assert "categories" in table_names
        assert "transactions" in table_names
        assert "budgets" in table_names

        # 3. Check current revision
        command.current(alembic_cfg)

        # 4. Downgrade to base
        command.downgrade(alembic_cfg, "base")
        inspector_post = inspect(engine)
        post_tables = inspector_post.get_table_names()
        assert "transactions" not in post_tables
        assert "budgets" not in post_tables
        assert "categories" not in post_tables
        engine.dispose()

    finally:
        if os.path.exists(test_alembic_db):
            os.remove(test_alembic_db)


# --- 6. SECURITY AUDIT ---

def test_gitignore_protects_env():
    """Verifies that .env files are explicitly ignored in .gitignore."""
    gitignore_path = ".gitignore"
    assert os.path.exists(gitignore_path)
    with open(gitignore_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert ".env" in content


def test_env_example_has_no_real_secrets():
    """Verifies that .env.example only contains placeholders."""
    example_path = "backend/.env.example"
    assert os.path.exists(example_path)
    with open(example_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "your_mysql_password" in content
    assert "your_llm_api_key_here" in content
