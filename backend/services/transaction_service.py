"""Transaction domain service encapsulating database queries, validations, and business logic."""

from datetime import date
from typing import List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.schemas.transaction import TransactionCreate, TransactionUpdate


class TransactionService:
    """Service layer handling transaction operations, keeping routers lean."""

    @staticmethod
    def resolve_category(db: Session, category_id: Optional[int], category_name: Optional[str]) -> Category:
        """Finds or resolves a valid category record."""
        if category_id is not None:
            category = db.query(Category).filter(Category.id == category_id).first()
            if not category:
                raise ValueError(f"Category with ID {category_id} does not exist.")
            return category

        if category_name:
            # Case-insensitive substring search (e.g. 'Food' matches 'Food & Groceries')
            category = db.query(Category).filter(
                func.lower(Category.name).like(f"%{category_name.strip().lower()}%")
            ).first()
            if category:
                return category

        # If neither or not found, check if a general fallback exists
        fallback = db.query(Category).first()
        if fallback:
            return fallback

        raise ValueError("No valid category could be resolved. Please specify an existing category_id.")

    @classmethod
    def create_transaction(cls, db: Session, payload: TransactionCreate) -> Transaction:
        """Creates and persists a new transaction in the database."""
        category = cls.resolve_category(db, payload.category_id, payload.category)

        tx = Transaction(
            amount=payload.amount,
            type=payload.type,
            description=payload.description,
            date=payload.date,
            category_id=category.id,
            user_id=category.user_id,
        )
        db.add(tx)
        db.commit()
        db.refresh(tx)
        return tx

    @staticmethod
    def get_transaction_by_id(db: Session, transaction_id: int) -> Optional[Transaction]:
        """Retrieves a single transaction by ID."""
        return db.query(Transaction).filter(Transaction.id == transaction_id).first()

    @staticmethod
    def get_transactions(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        transaction_type: Optional[str] = None,
        category_id: Optional[int] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[Transaction]:
        """Retrieves transactions with filtering and pagination."""
        query = db.query(Transaction)

        if transaction_type:
            query = query.filter(Transaction.type == transaction_type.lower())
        if category_id is not None:
            query = query.filter(Transaction.category_id == category_id)
        if start_date:
            query = query.filter(Transaction.date >= start_date)
        if end_date:
            query = query.filter(Transaction.date <= end_date)

        # Most recent first
        query = query.order_by(Transaction.date.desc(), Transaction.id.desc())
        return query.offset(skip).limit(limit).all()

    @staticmethod
    def update_transaction(
        db: Session,
        transaction_id: int,
        payload: TransactionUpdate,
    ) -> Optional[Transaction]:
        """Updates an existing transaction, checking category validity if updated."""
        tx = db.query(Transaction).filter(Transaction.id == transaction_id).first()
        if not tx:
            return None

        update_data = payload.model_dump(exclude_unset=True)

        if "category_id" in update_data and update_data["category_id"] is not None:
            cat = db.query(Category).filter(Category.id == update_data["category_id"]).first()
            if not cat:
                raise ValueError(f"Category with ID {update_data['category_id']} does not exist.")

        for key, value in update_data.items():
            if value is not None and hasattr(tx, key):
                setattr(tx, key, value)

        db.commit()
        db.refresh(tx)
        return tx

    @staticmethod
    def delete_transaction(db: Session, transaction_id: int) -> bool:
        """Deletes a transaction by ID."""
        tx = db.query(Transaction).filter(Transaction.id == transaction_id).first()
        if not tx:
            return False
        db.delete(tx)
        db.commit()
        return True
