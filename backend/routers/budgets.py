"""FastAPI router for Budget management and calculation endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.core.dependencies import get_scoped_db
from backend.schemas.budget import BudgetCreate, BudgetUpdate, BudgetResponse
from backend.services.budget_service import BudgetService

router = APIRouter(
    prefix="/budgets",
    tags=["Budgets"],
)


@router.post(
    "",
    response_model=BudgetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new budget",
    description="Configures a monthly spending limit for an expense category, calculating initial metrics.",
)
def create_budget(
    payload: BudgetCreate,
    db: Session = Depends(get_scoped_db),
):
    try:
        return BudgetService.create_budget(db, payload)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(err),
        )


@router.get(
    "",
    response_model=List[BudgetResponse],
    status_code=status.HTTP_200_OK,
    summary="List all budgets with spending calculations",
    description="Retrieves budgets enriched with actual spending, remaining allowance, utilization %, and over-budget flags.",
)
def list_budgets(
    month: Optional[int] = Query(
        None,
        ge=1,
        le=12,
        description="Filter budgets by calendar month.",
    ),
    year: Optional[int] = Query(
        None,
        ge=2000,
        le=2100,
        description="Filter budgets by calendar year.",
    ),
    category_id: Optional[int] = Query(
        None,
        description="Filter budgets by category ID.",
    ),
    db: Session = Depends(get_scoped_db),
):
    return BudgetService.get_budgets(
        db=db,
        month=month,
        year=year,
        category_id=category_id,
    )


@router.get(
    "/{id}",
    response_model=BudgetResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve an individual budget",
    description="Fetches a budget by ID with real-time financial spending calculations.",
)
def get_budget(
    id: int,
    db: Session = Depends(get_scoped_db),
):
    budget = BudgetService.get_budget_by_id(db, id)
    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Budget with ID {id} was not found.",
        )
    return budget


@router.put(
    "/{id}",
    response_model=BudgetResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a budget",
    description="Updates a budget limit or period (supports partial updates).",
)
def update_budget(
    id: int,
    payload: BudgetUpdate,
    db: Session = Depends(get_scoped_db),
):
    try:
        updated = BudgetService.update_budget(db, id, payload)
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Budget with ID {id} was not found.",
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
    summary="Delete a budget",
    description="Permanently deletes a monthly budget configuration.",
)
def delete_budget(
    id: int,
    db: Session = Depends(get_scoped_db),
):
    success = BudgetService.delete_budget(db, id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Budget with ID {id} was not found.",
        )
    return {"message": f"Budget {id} deleted successfully."}
