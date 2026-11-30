"""Idempotent per-user category seeding."""
from backend.models.category import Category

STANDARD_CATEGORIES = [
    {"name": "Food & Groceries", "type": "expense"},
    {"name": "Transport", "type": "expense"},
    {"name": "Utilities", "type": "expense"},
    {"name": "Shopping", "type": "expense"},
    {"name": "Entertainment", "type": "expense"},
    {"name": "Health & Medical", "type": "expense"},
    {"name": "Other Expense", "type": "expense"},
    {"name": "Salary", "type": "income"},
    {"name": "Freelance", "type": "income"},
    {"name": "Investments", "type": "income"},
    {"name": "Other Income", "type": "income"},
]


def seed_categories(db, user_id=None, commit=True):
    user_id = user_id if user_id is not None else db.info.get("user_id")
    if user_id is None:
        raise ValueError("Category seeding requires an explicit account.")
    created = 0
    for data in STANDARD_CATEGORIES:
        existing = db.query(Category).filter(Category.user_id == user_id, Category.name == data["name"]).first()
        if not existing:
            db.add(Category(user_id=user_id, **data))
            created += 1
    if commit:
        db.commit()
    else:
        db.flush()
    return {"created": created, "existing": len(STANDARD_CATEGORIES) - created, "total": len(STANDARD_CATEGORIES)}
