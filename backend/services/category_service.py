"""Category domain service handling database operations, validation, and constraints."""

from typing import List, Optional
from sqlalchemy.orm import Session

from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.models.budget import Budget
from backend.schemas.category import CategoryCreate, CategoryUpdate


class CategoryService:
    """Service layer for financial category management."""

    @staticmethod
    def create_category(db: Session, payload: CategoryCreate) -> Category:
        """Creates a new category, ensuring name uniqueness."""
        name_clean = payload.name.strip()
        existing = db.query(Category).filter(Category.name.ilike(name_clean), Category.user_id == db.info.get("scope_user_id", db.info["user_id"])).first()
        if existing:
            raise ValueError(f"Category with name '{name_clean}' already exists.")

        cat = Category(name=name_clean, type=payload.type)
        db.add(cat)
        db.commit()
        db.refresh(cat)
        return cat

    @staticmethod
    def get_categories(
        db: Session,
        category_type: Optional[str] = None,
    ) -> List[Category]:
        """Retrieves categories with optional filtering by type ('income' or 'expense')."""
        query = db.query(Category)
        if category_type:
            query = query.filter(Category.type == category_type.lower())
        return query.order_by(Category.name.asc()).all()

    @staticmethod
    def get_category_by_id(db: Session, category_id: int) -> Optional[Category]:
        """Retrieves a single category by ID."""
        return db.query(Category).filter(Category.id == category_id).first()

    @staticmethod
    def update_category(
        db: Session,
        category_id: int,
        payload: CategoryUpdate,
    ) -> Optional[Category]:
        """Updates category name or type, verifying uniqueness and budget rules."""
        cat = db.query(Category).filter(Category.id == category_id).first()
        if not cat:
            return None

        update_data = payload.model_dump(exclude_unset=True)

        if "name" in update_data and update_data["name"] is not None:
            new_name = update_data["name"].strip()
            conflict = db.query(Category).filter(
                Category.name.ilike(new_name),
                Category.id != category_id,
                Category.user_id == cat.user_id,
            ).first()
            if conflict:
                raise ValueError(f"Category with name '{new_name}' already exists.")
            cat.name = new_name

        if "type" in update_data and update_data["type"] is not None:
            new_type = update_data["type"].lower()
            if new_type == "income" and cat.type == "expense":
                # Check if budgets are assigned to this category
                has_budgets = db.query(Budget).filter(Budget.category_id == category_id).count() > 0
                if has_budgets:
                    raise ValueError(
                        f"Cannot change category '{cat.name}' to 'income' because it has active budgets. "
                        f"Remove the associated budgets first."
                    )
            cat.type = new_type

        db.commit()
        db.refresh(cat)
        return cat

    @staticmethod
    def delete_category(db: Session, category_id: int) -> bool:
        """Deletes a category, enforcing RESTRICT if transactions reference it."""
        cat = db.query(Category).filter(Category.id == category_id).first()
        if not cat:
            return False

        # Verify no transactions reference this category
        has_transactions = db.query(Transaction).filter(
            Transaction.category_id == category_id
        ).count() > 0

        if has_transactions:
            raise ValueError(
                f"Cannot delete category '{cat.name}' because it is referenced by existing transactions. "
                f"Reassign or delete the transactions first."
            )

        db.delete(cat)
        db.commit()
        return True
