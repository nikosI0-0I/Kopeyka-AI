"""FastAPI router for Transaction management endpoints."""

from datetime import date
from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.core.dependencies import get_scoped_db
from backend.schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionResponse,
)
from backend.services.transaction_service import TransactionService

router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new transaction",
    description="Creates a persistent income or expense transaction in the database.",
)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_scoped_db),
):
    try:
        tx = TransactionService.create_transaction(db, payload)
        return tx
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(err),
        )


@router.get(
    "",
    response_model=List[TransactionResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve all transactions",
    description="Retrieves a list of transactions with optional filtering and pagination.",
)
def list_transactions(
    skip: int = Query(0, ge=0, description="Pagination offset (records to skip)."),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return."),
    type: Optional[Literal["income", "expense"]] = Query(
        None,
        description="Filter by transaction type ('income' or 'expense').",
    ),
    category_id: Optional[int] = Query(
        None,
        description="Filter transactions by specific category ID.",
    ),
    start_date: Optional[date] = Query(
        None,
        description="Filter transactions occurring on or after this date.",
    ),
    end_date: Optional[date] = Query(
        None,
        description="Filter transactions occurring on or before this date.",
    ),
    db: Session = Depends(get_scoped_db),
):
    return TransactionService.get_transactions(
        db=db,
        skip=skip,
        limit=limit,
        transaction_type=type,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/{id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve an individual transaction",
    description="Fetches a single transaction by its unique database ID.",
)
def get_transaction(
    id: int,
    db: Session = Depends(get_scoped_db),
):
    tx = TransactionService.get_transaction_by_id(db, id)
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction with ID {id} was not found.",
        )
    return tx


@router.put(
    "/{id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Update an existing transaction",
    description="Updates transaction details (supports partial updates).",
)
def update_transaction(
    id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_scoped_db),
):
    try:
        updated = TransactionService.update_transaction(db, id, payload)
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID {id} was not found.",
            )
        return updated
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(err),
        )


@router.delete(
    "/{id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a transaction",
    description="Permanently deletes a transaction record from the database.",
)
def delete_transaction(
    id: int,
    db: Session = Depends(get_scoped_db),
):
    success = TransactionService.delete_transaction(db, id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction with ID {id} was not found.",
        )
    return {"message": f"Transaction {id} deleted successfully."}
