"""Pydantic schemas for CSV transaction import operations.

Defines models for row-level parsing, validation diagnostics, preview representations,
and import confirmation summaries.
"""

import datetime as dt
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class CSVRowValidationError(BaseModel):
    """Specific validation issue found in an imported CSV row."""

    field: Optional[str] = Field(
        default=None,
        description="Name of the affected column or field, or None if row-level.",
    )
    message: str = Field(
        ...,
        description="Human-readable explanation of the validation failure.",
    )


class CSVRowPreview(BaseModel):
    """Parsed representation of a single CSV row with validation and duplicate state."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    row_number: int = Field(
        ...,
        description="1-based index of the row in the uploaded CSV file.",
        examples=[2],
    )
    raw_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="Raw values read from the CSV row, sanitized to ensure compatibility.",
    )
    date: Optional[dt.date] = Field(
        default=None,
        description="Parsed transaction date.",
        examples=["2026-11-20"],
    )
    amount: Optional[Decimal] = Field(
        default=None,
        description="Parsed positive transaction amount in EUR.",
        examples=[45.50],
    )
    type: Optional[Literal["income", "expense"]] = Field(
        default=None,
        description="Resolved transaction type.",
        examples=["expense"],
    )
    description: Optional[str] = Field(
        default=None,
        description="Cleaned transaction narrative.",
        examples=["Groceries at Rimi"],
    )
    category_id: Optional[int] = Field(
        default=None,
        description="Resolved database category ID.",
        examples=[1],
    )
    category_name: Optional[str] = Field(
        default=None,
        description="Resolved category name.",
        examples=["Food & Groceries"],
    )
    is_duplicate: bool = Field(
        default=False,
        description="True if identical transaction already exists in DB or earlier in file.",
    )
    is_valid: bool = Field(
        default=True,
        description="True if all fields are valid and ready to be imported.",
    )
    validation_errors: List[CSVRowValidationError] = Field(
        default_factory=list,
        description="List of validation errors found in this row.",
    )


class CSVPreviewResponse(BaseModel):
    """Preview summary returned to the client before committing transactions to the database."""

    import_id: str = Field(
        ...,
        description="Unique identifier of the staged import session.",
    )
    filename: str = Field(
        ...,
        description="Name of the uploaded file.",
    )
    total_rows: int = Field(
        ...,
        description="Total number of data rows in the CSV file.",
    )
    valid_rows: int = Field(
        ...,
        description="Count of rows that can be successfully imported.",
    )
    duplicate_rows: int = Field(
        ...,
        description="Count of rows flagged as duplicates.",
    )
    invalid_rows: int = Field(
        ...,
        description="Count of rows with validation or parsing errors.",
    )
    detected_columns: Dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of standard fields (date, amount, etc.) to detected CSV header names.",
    )
    rows: List[CSVRowPreview] = Field(
        default_factory=list,
        description="Preview of parsed and validated rows.",
    )
    expires_in_seconds: int = Field(
        default=3600,
        description="Seconds before the staged preview session expires.",
    )


class CSVConfirmRequest(BaseModel):
    """Payload to confirm and persist a previously previewed CSV import session."""

    import_id: str = Field(
        ...,
        description="Unique session ID returned from the preview endpoint.",
    )
    skip_duplicates: bool = Field(
        default=True,
        description="Whether to skip rows flagged as duplicates or reject them.",
    )
    skip_invalid: bool = Field(
        default=True,
        description="Whether to skip invalid rows and import the remaining valid ones.",
    )


class CSVImportSummaryResponse(BaseModel):
    """Summary of the completed or attempted import operation."""

    import_id: str = Field(
        ...,
        description="Identifier of the processed import session.",
    )
    status: Literal["completed", "failed", "already_confirmed"] = Field(
        ...,
        description="Outcome status of the import operation.",
    )
    total_processed: int = Field(
        ...,
        description="Total rows evaluated during import.",
    )
    imported_count: int = Field(
        ...,
        description="Number of transactions successfully inserted into the database.",
    )
    skipped_duplicates_count: int = Field(
        ...,
        description="Number of duplicate rows skipped.",
    )
    failed_count: int = Field(
        ...,
        description="Number of rows that failed validation or insertion.",
    )
    errors: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Diagnostic details for failed rows.",
    )
    imported_transaction_ids: List[int] = Field(
        default_factory=list,
        description="Primary key IDs of the newly created transactions.",
    )
