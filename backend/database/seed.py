"""Idempotent database seeding service for standard categories."""

import logging
from typing import Dict, List
from sqlalchemy.orm import Session
from backend.models.category import Category

logger = logging.getLogger(__name__)

STANDARD_CATEGORIES: List[Dict[str, str]] = [
    # Expense categories
    {"name": "Food & Groceries", "type": "expense"},
    {"name": "Transport", "type": "expense"},
    {"name": "Utilities", "type": "expense"},
    {"name": "Shopping", "type": "expense"},
    {"name": "Entertainment", "type": "expense"},
    {"name": "Health & Medical", "type": "expense"},
    {"name": "Other Expense", "type": "expense"},
    # Income categories
    {"name": "Salary", "type": "income"},
    {"name": "Freelance", "type": "income"},
    {"name": "Investments", "type": "income"},
    {"name": "Other Income", "type": "income"},
]


def seed_categories(db: Session) -> Dict[str, int]:
    """Idempotently seeds standard categories into the database.

    If a category already exists by name, it is preserved without throwing an error
    or creating duplicates.
    
    Returns:
        Dict with count of created, existing, and total categories.
    """
    created_count = 0
    existing_count = 0

    for cat_data in STANDARD_CATEGORIES:
        existing = db.query(Category).filter(Category.name == cat_data["name"]).first()
        if existing:
            existing_count += 1
            # Ensure type matches standard if it already existed
            if existing.type != cat_data["type"]:
                existing.type = cat_data["type"]
                db.add(existing)
        else:
            new_cat = Category(name=cat_data["name"], type=cat_data["type"])
            db.add(new_cat)
            created_count += 1

    db.commit()
    logger.info(
        f"Category seeding complete: {created_count} created, {existing_count} existing."
    )
    return {
        "created": created_count,
        "existing": existing_count,
        "total": created_count + existing_count,
    }
