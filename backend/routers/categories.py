"""FastAPI router for Category management endpoints."""

from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.core.dependencies import get_scoped_db
from backend.schemas.category import CategoryCreate, CategoryUpdate, CategoryResponse
from backend.services.category_service import CategoryService

router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
)


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new financial category",
    description="Creates a new category for classifying income or expense transactions.",
)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_scoped_db),
):
    try:
        return CategoryService.create_category(db, payload)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(err),
        )


@router.get(
    "",
    response_model=List[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List all categories",
    description="Retrieves a list of categories, optionally filtered by category type ('income' or 'expense').",
)
def list_categories(
    type: Optional[Literal["income", "expense"]] = Query(
        None,
        description="Filter categories by classification type.",
    ),
    db: Session = Depends(get_scoped_db),
):
    return CategoryService.get_categories(db, category_type=type)


@router.get(
    "/{id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve an individual category",
    description="Fetches a single category record by its unique identifier.",
)
def get_category(
    id: int,
    db: Session = Depends(get_scoped_db),
):
    category = CategoryService.get_category_by_id(db, id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with ID {id} was not found.",
        )
    return category


@router.put(
    "/{id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a category",
    description="Updates the name or classification type of an existing category.",
)
def update_category(
    id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_scoped_db),
):
    try:
        updated = CategoryService.update_category(db, id, payload)
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Category with ID {id} was not found.",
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
    summary="Delete a category",
    description="Deletes a category if not referenced by existing transactions (enforces RESTRICT).",
)
def delete_category(
    id: int,
    db: Session = Depends(get_scoped_db),
):
    try:
        success = CategoryService.delete_category(db, id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Category with ID {id} was not found.",
            )
        return {"message": f"Category {id} deleted successfully."}
    except ValueError as err:
        # Conflict / constraint violation due to referencing transactions
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(err),
        )
