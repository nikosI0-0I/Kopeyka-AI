"""Request-scoped ORM filters include aggregates and relationship loads.

Business services must use ORM queries, never raw SQL or bulk mutations.
Maintenance scripts explicitly configure user_id and is_admin in session.info.
"""
from sqlalchemy import event, inspect, select
from sqlalchemy.orm import Session, with_loader_criteria
from backend.models.ownership import OwnedRecord


@event.listens_for(Session, "do_orm_execute")
def scope_reads(state):
    if not state.is_select:
        return
    info = state.session.info
    if info.get("is_admin") and "scope_user_id" not in info:
        return
    owner = info.get("scope_user_id", info.get("user_id", -1))
    state.statement = state.statement.options(
        with_loader_criteria(OwnedRecord, lambda model: model.user_id == owner, include_aliases=True)
    )


@event.listens_for(Session, "before_flush")
def scope_writes(db, flush_context, instances):
    from backend.models.category import Category
    actor = db.info.get("user_id")
    owner = db.info.get("scope_user_id", actor)
    admin = db.info.get("is_admin", False)
    for record in db.new | db.dirty | db.deleted:
        if not isinstance(record, OwnedRecord):
            continue
        if actor is None:
            raise ValueError("An authenticated owner is required for financial writes.")
        if record in db.new:
            if record.user_id is None:
                record.user_id = owner
        elif inspect(record).attrs.user_id.history.has_changes():
            raise ValueError("Record ownership cannot be changed.")
        if (not admin or "scope_user_id" in db.info) and record.user_id != owner:
            raise ValueError("Record is outside the current workspace.")
        if record in db.deleted:
            continue
        if hasattr(record, "category_id"):
            category = record.__dict__.get("category") or db.query(Category).filter(Category.id == record.category_id).first()
            if category is None:
                from backend.models.transaction import Transaction
                exists = db.connection().execute(select(Category.__table__.c.user_id).where(
                    Category.__table__.c.id == record.category_id)).first()
                if exists:
                    raise ValueError("Category must belong to the record owner.")
                if isinstance(record, Transaction):
                    continue  # The database enforces the missing-category foreign key.
                raise ValueError(f"Category ID {record.category_id} does not exist.")
            if category.user_id != record.user_id:
                raise ValueError("Category must belong to the record owner.")
