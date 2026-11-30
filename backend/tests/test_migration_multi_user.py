"""Verify ownership upgrades preserve historical data and never auto-claim it."""
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
import pytest


def test_upgrade_preserves_legacy_records_under_inactive_owner(tmp_path):
    cfg = Config("alembic.ini")
    url = "sqlite:///" + str(tmp_path / "legacy.db").replace("\\", "/")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "242d8672b9ad")
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("INSERT INTO categories (id,name,type) VALUES (1,'Food','expense')"))
        db.execute(text("INSERT INTO transactions (amount,type,description,date,category_id) "
                        "VALUES (12.50,'expense','Legacy meal','2026-11-01',1)"))
        db.execute(text("INSERT INTO budgets (category_id,monthly_limit,month,year) VALUES (1,100,11,2026)"))
    command.upgrade(cfg, "head")
    with engine.connect() as db:
        owner = db.execute(text("SELECT id,is_active,hashed_password FROM users")).one()
        assert owner.is_active == 0 and owner.hashed_password == "!"
        for table in ("categories", "transactions", "budgets"):
            assert db.execute(text(f"SELECT user_id FROM {table}")).scalar_one() == owner.id
        assert db.execute(text("SELECT amount FROM transactions")).scalar_one() == 12.50
    # A second run is idempotent.
    command.upgrade(cfg, "head")
    engine.dispose()


def test_populated_accounts_cannot_be_silently_removed_by_downgrade(tmp_path):
    cfg = Config("alembic.ini")
    url = "sqlite:///" + str(tmp_path / "accounts.db").replace("\\", "/")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("INSERT INTO users (email,hashed_password,full_name,is_active,role) "
                        "VALUES ('owner@example.com','!','Owner',1,'user')"))
    with pytest.raises(RuntimeError, match="backup"):
        command.downgrade(cfg, "242d8672b9ad")
    with engine.connect() as db:
        assert db.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 1
    engine.dispose()
