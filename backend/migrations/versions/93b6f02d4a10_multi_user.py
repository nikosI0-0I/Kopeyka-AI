"""Accounts, token sessions, record ownership, and expense planner.

Revision ID: 93b6f02d4a10
Revises: 242d8672b9ad
"""
from alembic import op
import sqlalchemy as sa

revision = "93b6f02d4a10"
down_revision = "242d8672b9ad"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.CheckConstraint("role IN ('user', 'admin')", name="check_user_role"))
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table("user_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("access_token_hash", sa.String(64), nullable=False),
        sa.Column("refresh_token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False))
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    conn = op.get_bind()
    legacy_id = None
    if conn.execute(sa.text("SELECT COUNT(*) FROM categories")).scalar():
        users = sa.table("users", sa.column("id"), sa.column("email"), sa.column("hashed_password"),
                         sa.column("full_name"), sa.column("is_active"), sa.column("role"))
        conn.execute(users.insert().values(email="legacy@migration.invalid", hashed_password="!",
                                          full_name="Legacy workspace", is_active=False, role="user"))
        legacy_id = conn.execute(sa.select(users.c.id).where(users.c.email == "legacy@migration.invalid")).scalar()

    for table in ("categories", "transactions", "budgets"):
        op.add_column(table, sa.Column("user_id", sa.Integer(), nullable=True))
        if legacy_id is not None:
            target = sa.table(table, sa.column("user_id"))
            conn.execute(target.update().values(user_id=legacy_id))
        with op.batch_alter_table(table) as batch:
            batch.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(f"fk_{table}_user", "users", ["user_id"], ["id"], ondelete="RESTRICT")
            batch.create_index(f"ix_{table}_user_id", ["user_id"])
    with op.batch_alter_table("categories") as batch:
        batch.drop_index("ix_categories_name")
        batch.create_index("ix_categories_name", ["name"], unique=False)
        batch.create_unique_constraint("uq_category_owner_name", ["user_id", "name"])

    op.create_table("calendar_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("notes", sa.String(1000), nullable=False),
        sa.Column("is_paid", sa.Boolean(), nullable=False),
        sa.CheckConstraint("amount > 0", name="check_calendar_amount"))
    op.create_index("ix_calendar_events_user_id", "calendar_events", ["user_id"])
    op.create_index("ix_calendar_events_date", "calendar_events", ["date"])


def downgrade():

    conn = op.get_bind()
    # Refuse to discard accounts or plans. An empty database or legacy-only
    # workspace can safely return to the previous single-workspace schema.
    active_accounts = conn.execute(sa.text(
        "SELECT COUNT(*) FROM users WHERE email != 'legacy@migration.invalid'")).scalar()
    if active_accounts or conn.execute(sa.text("SELECT COUNT(*) FROM calendar_events")).scalar():
        raise RuntimeError("Restore a pre-migration backup to roll back populated multi-user data safely.")
    op.drop_table("calendar_events")
    op.drop_table("user_sessions")
    with op.batch_alter_table("categories") as batch:
        batch.drop_constraint("uq_category_owner_name", type_="unique")
        batch.drop_index("ix_categories_name")
        batch.create_index("ix_categories_name", ["name"], unique=True)
    for table in ("budgets", "transactions", "categories"):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_user", type_="foreignkey")
            batch.drop_index(f"ix_{table}_user_id")
            batch.drop_column("user_id")
    op.drop_table("users")
