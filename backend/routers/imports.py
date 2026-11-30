"""FastAPI router for CSV Transaction Import operations.

Provides endpoints for two-stage staged import (preview -> confirm) and single-step direct import.
"""

import logging
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.core.dependencies import get_scoped_db
from backend.schemas.csv_import import (
    CSVPreviewResponse,
    CSVConfirmRequest,
    CSVImportSummaryResponse,
)
from backend.services.csv_import_service import CSVImportService, staging_storage

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["CSV Import"],
)


@router.post(
    "/imports/csv/preview",
    response_model=CSVPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload and preview a CSV file for import",
    description="Validates CSV structure, extracts rows, identifies duplicates and errors, and stages for confirmation.",
)
async def preview_csv_import(
    file: UploadFile = File(..., description="CSV file containing transactions to import."),
    db: Session = Depends(get_scoped_db),
):
    """Parses an uploaded CSV file and returns diagnostic row-level previews."""
    try:
        content = await CSVImportService.read_uploaded_file(file)
        return CSVImportService.parse_and_preview(
            db=db,
            content=content,
            filename=file.filename or "transactions.csv",
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error(f"Unexpected error during CSV preview: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while processing the CSV file. Please verify file formatting.",
        )


@router.post(
    "/imports/csv/confirm",
    response_model=CSVImportSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm and commit staged CSV import",
    description="Commits valid staged transactions to the database atomically, rechecking duplicates immediately prior to insertion.",
)
def confirm_csv_import(
    payload: CSVConfirmRequest,
    db: Session = Depends(get_scoped_db),
):
    """Executes atomic database transaction committing staged preview rows."""
    try:
        return CSVImportService.confirm_import(db=db, payload=payload)
    except ValueError as val_err:
        err_msg = str(val_err)
        if "not found" in err_msg.lower() or "expired" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=err_msg,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err_msg,
        )
    except RuntimeError as r_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(r_err),
        )
    except Exception as exc:
        logger.error(f"Unexpected error during import confirmation: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected database error occurred during import confirmation.",
        )


@router.post(
    "/transactions/import",
    response_model=CSVImportSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Direct single-step CSV transaction import",
    description="Uploads, validates, and immediately imports CSV transactions in a single atomic transaction.",
)
async def direct_csv_import(
    file: UploadFile = File(..., description="CSV file to import immediately."),
    skip_duplicates: bool = Query(
        True,
        description="Whether to skip duplicate transactions or fail them.",
    ),
    skip_invalid: bool = Query(
        True,
        description="Whether to skip invalid rows and import the remaining valid ones.",
    ),
    db: Session = Depends(get_scoped_db),
):
    """Single-step direct import endpoint."""
    try:
        content = await CSVImportService.read_uploaded_file(file)
        return CSVImportService.import_direct(
            db=db,
            content=content,
            filename=file.filename or "transactions.csv",
            skip_duplicates=skip_duplicates,
            skip_invalid=skip_invalid,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error(f"Unexpected error during direct CSV import: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while importing transactions. Please check file structure.",
        )


@router.get(
    "/imports/{import_id}",
    status_code=status.HTTP_200_OK,
    summary="Get status of a staged import session",
)
def get_import_session_status(import_id: str, db: Session = Depends(get_scoped_db)):
    """Retrieves session status for a staged import ID."""
    staged = staging_storage.get(import_id)
    if (not staged or staged.user_id != db.info["user_id"]
            or staged.workspace_user_id != db.info.get("scope_user_id")):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Import session '{import_id}' not found or has expired.",
        )
    return {
        "import_id": staged.import_id,
        "filename": staged.filename,
        "status": staged.status,
        "total_rows": len(staged.rows),
        "created_at": staged.created_at,
    }
