"""CSV Transaction Import Service.

Encapsulates streaming upload validation, resilient CSV parsing, column mapping,
data cleaning, duplicate detection, atomic confirmation, and staging session management.
"""

import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
import io
import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from fastapi import UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.models.category import Category
from backend.models.transaction import Transaction
from backend.schemas.csv_import import (
    CSVRowPreview,
    CSVRowValidationError,
    CSVPreviewResponse,
    CSVConfirmRequest,
    CSVImportSummaryResponse,
)

logger = logging.getLogger(__name__)

# Maximum file size (5 MB default)
MAX_CSV_BYTES = 5 * 1024 * 1024

# Transaction type synonym map
TRANSACTION_TYPE_MAP: Dict[str, str] = {
    "income": "income", "in": "income", "credit": "income", "cr": "income", "+": "income",
    "expense": "expense", "out": "expense", "debit": "expense", "dr": "expense", "-": "expense",
}

# Column header synonym mappings
COLUMN_SYNONYMS: Dict[str, List[str]] = {    "date": [
        "date",
        "transaction_date",
        "trans_date",
        "posting_date",
        "datum",
        "fecha",
        "valuta",
    ],
    "amount": [
        "amount",
        "sum",
        "value",
        "total",
        "cena",
        "betrag",
        "importe",
        "cost",
        "summa",
    ],
    "description": [
        "description",
        "desc",
        "payee",
        "memo",
        "details",
        "narrative",
        "title",
        "name",
        "apraksts",
    ],
    "category": [
        "category",
        "category_name",
        "kategorija",
        "rubrique",
        "kategorie",
    ],
    "type": [
        "type",
        "transaction_type",
        "direction",
        "dr_cr",
        "tips",
    ],
}


class StagedImport:
    """Thread-safe in-memory representation of a staged import session."""

    def __init__(
        self,
        import_id: str,
        filename: str,
        rows: List[CSVRowPreview],
        detected_columns: Dict[str, str],
        ttl_seconds: int = 3600,
        user_id: int | None = None,
    ):
        self.user_id = user_id
        self.workspace_user_id = None
        self.import_id = import_id
        self.filename = filename
        self.rows = rows
        self.detected_columns = detected_columns
        self.created_at = time.time()
        self.ttl_seconds = ttl_seconds
        self.status = "PENDING"  # PENDING, CONFIRMED, EXPIRED
        self.lock = threading.Lock()

    def is_expired(self) -> bool:
        return (time.time() - self.created_at) > self.ttl_seconds


class ImportStagingStorage:
    """In-memory store for staged preview sessions with thread safety and TTL cleanup."""

    def __init__(self):
        self._sessions: Dict[str, StagedImport] = {}
        self._lock = threading.Lock()

    def save(self, staged: StagedImport) -> None:
        with self._lock:
            self._cleanup_expired()
            self._sessions[staged.import_id] = staged

    def get(self, import_id: str) -> Optional[StagedImport]:
        with self._lock:
            self._cleanup_expired()
            staged = self._sessions.get(import_id)
            if staged and staged.is_expired():
                staged.status = "EXPIRED"
                return None
            return staged

    def _cleanup_expired(self) -> None:
        """Removes sessions older than their TTL."""
        expired_keys = [
            k for k, v in self._sessions.items() if v.is_expired()
        ]
        for k in expired_keys:
            del self._sessions[k]


staging_storage = ImportStagingStorage()


class CSVImportService:
    """Service handling CSV validation, resilient parsing, duplicate detection, and import."""

    @classmethod
    async def read_uploaded_file(
        cls,
        upload_file: UploadFile,
        max_bytes: Optional[int] = None,
    ) -> str:
        """Reads and validates an uploaded CSV file safely in chunks.

        Enforces file size limit during reading to prevent memory exhaustion,
        verifies file extension, decodes UTF-8/Latin-1, and cleans null bytes.
        """
        limit = max_bytes if max_bytes is not None else MAX_CSV_BYTES
        filename = upload_file.filename or ""
        if not filename.lower().endswith(".csv"):
            raise ValueError(
                f"Invalid file type '{filename}'. Only CSV files (.csv) are supported."
            )

        total_bytes = 0
        chunks = []

        while True:
            chunk = await upload_file.read(65536)  # 64 KB chunks
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > limit:
                mb = limit / (1024 * 1024)
                limit_str = f"{mb:.1f} MB" if mb < 1 else f"{int(mb)} MB"
                raise ValueError(
                    f"Uploaded file exceeds maximum allowed limit of {limit_str} ({limit} bytes)."
                )
            chunks.append(chunk)

        raw_bytes = b"".join(chunks)
        if len(raw_bytes.strip()) == 0:
            raise ValueError("Uploaded CSV file is empty.")

        # Decode handling UTF-8 with BOM or fallback to Latin-1
        try:
            content = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                content = raw_bytes.decode("latin-1")
            except Exception as exc:
                logger.warning(f"Could not decode CSV file '{filename}': {exc}")
                raise ValueError("Uploaded file could not be decoded as text. Please upload a valid UTF-8 CSV.")

        # Strip null bytes to avoid NUL injection
        content = content.replace("\0", "")
        return content

    @classmethod
    def detect_delimiter(cls, content: str) -> str:
        """Determines the CSV delimiter (comma, semicolon, tab)."""
        sample = content[:4096]
        lines = [line.strip() for line in sample.splitlines() if line.strip()]
        if not lines:
            return ","

        first_line = lines[0]
        # Count candidate delimiters
        counts = {
            ",": first_line.count(","),
            ";": first_line.count(";"),
            "\t": first_line.count("\t"),
        }
        best_delimiter = max(counts, key=counts.get)
        return best_delimiter if counts[best_delimiter] > 0 else ","

    @classmethod
    def map_columns(cls, headers: List[str]) -> Tuple[Dict[str, str], List[str]]:
        """Maps canonical field names (date, amount, description, category, type) to header strings."""
        detected: Dict[str, str] = {}
        missing_required: List[str] = []

        normalized_headers = {h.strip().lower(): h for h in headers if h}

        for canonical, synonyms in COLUMN_SYNONYMS.items():
            for syn in synonyms:
                if syn in normalized_headers:
                    detected[canonical] = normalized_headers[syn]
                    break

        # Check required columns: date, amount, description
        for req in ["date", "amount", "description"]:
            if req not in detected:
                missing_required.append(req)

        return detected, missing_required

    @staticmethod
    def parse_date(value: str) -> Tuple[Optional[dt.date], Optional[str]]:
        """Parses diverse date formats (YYYY-MM-DD, DD/MM/YYYY, MM/DD/YYYY, DD.MM.YYYY)."""
        clean = value.strip()
        if not clean:
            return None, "Date value is empty."

        # Common format candidates
        formats = [
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%m/%d/%Y",
            "%d.%m.%Y",
            "%Y/%m/%d",
            "%d-%m-%Y",
            "%Y.%m.%d",
        ]

        for fmt in formats:
            try:
                parsed_dt = dt.datetime.strptime(clean, fmt)
                return parsed_dt.date(), None
            except ValueError:
                continue

        # Try ISO fallback
        try:
            return dt.date.fromisoformat(clean), None
        except ValueError:
            pass

        return None, f"Unrecognized date format '{clean}'. Expected formats: YYYY-MM-DD, DD/MM/YYYY, DD.MM.YYYY."

    @staticmethod
    def parse_amount(value: str) -> Tuple[Optional[Decimal], Optional[str], Optional[str]]:
        """Parses amounts with currency symbols, decimal commas/dots, and determines implied sign.

        Returns:
            Tuple of (amount: Decimal, implied_type: Optional[str], error: Optional[str])
        """
        clean = value.strip()
        if not clean:
            return None, None, "Amount value is empty."

        # Strip currency symbols and letters
        clean = re.sub(r"[€$£EUR|USD|GBP]", "", clean, flags=re.IGNORECASE).strip()

        is_negative = False
        if clean.startswith("-") or clean.startswith("(") and clean.endswith(")"):
            is_negative = True
            clean = clean.replace("-", "").replace("(", "").replace(")", "").strip()
        elif clean.startswith("+"):
            clean = clean.replace("+", "").strip()

        # Handle decimal separators:
        # e.g. 1.250,50 -> 1250.50, or 1,250.50 -> 1250.50
        if "," in clean and "." in clean:
            if clean.find(",") < clean.find("."):
                # 1,250.50
                clean = clean.replace(",", "")
            else:
                # 1.250,50
                clean = clean.replace(".", "").replace(",", ".")
        elif "," in clean:
            # 12,50
            clean = clean.replace(",", ".")

        try:
            dec = Decimal(clean)
            if dec <= 0:
                return None, None, "Transaction amount must be strictly greater than 0."
            
            # Round to 2 decimal places
            amount = round(dec, 2)
            implied_type = "expense" if is_negative else "income"
            return amount, implied_type, None
        except (InvalidOperation, ValueError):
            return None, None, f"Invalid numerical amount: '{value}'."

    @staticmethod
    def resolve_category_for_row(
        db: Session,
        raw_name: Optional[str],
        resolved_type: str,
        categories_cache: Dict[str, Category],
    ) -> Tuple[Optional[Category], Optional[str]]:
        """Resolves an existing Category record or falls back to 'Other Expense' / 'Other Income'."""
        if raw_name:
            clean_name = raw_name.strip().lower()
            # Exact or substring match in cache
            if clean_name in categories_cache:
                cat = categories_cache[clean_name]
                return cat, None

            for name, cat in categories_cache.items():
                if clean_name in name or name in clean_name:
                    return cat, None

        # Fallback category
        fallback_name = "Other Expense" if resolved_type == "expense" else "Other Income"
        fallback_key = fallback_name.lower()
        if fallback_key in categories_cache:
            return categories_cache[fallback_key], None

        # Fallback to any category matching the type
        for cat in categories_cache.values():
            if cat.type == resolved_type:
                return cat, None

        # If still none, any category
        if categories_cache:
            return next(iter(categories_cache.values())), None

        return None, "No category available in the database."

    @classmethod
    def parse_and_preview(
        cls,
        db: Session,
        content: str,
        filename: str,
    ) -> CSVPreviewResponse:
        """Parses CSV content with error resilience, handles malformed rows, and checks duplicates."""
        delimiter = cls.detect_delimiter(content)
        reader = csv.reader(io.StringIO(content), delimiter=delimiter)

        try:
            raw_header = next(reader)
        except StopIteration:
            raise ValueError("Uploaded CSV file has no content.")

        clean_header = [h.strip() for h in raw_header]
        if not clean_header or all(not h for h in clean_header):
            raise ValueError("CSV header row is empty.")

        detected_columns, missing_required = cls.map_columns(clean_header)
        if missing_required:
            raise ValueError(
                f"Missing required columns in CSV header: {', '.join(missing_required)}. "
                f"Detected columns: {detected_columns}."
            )

        # Preload categories into cache
        all_categories = db.query(Category).all()
        categories_cache = {c.name.lower(): c for c in all_categories}

        # Preload existing transactions from DB for duplicate checking
        # To avoid unbounded memory in very large DBs, check matching candidates
        rows_preview: List[CSVRowPreview] = []
        seen_in_batch: Set[Tuple[Any, ...]] = set()

        row_index = 1  # 1-based data row counter (header was row 1, data starts row 2)

        for line_elements in reader:
            row_index += 1
            if not line_elements or all(not c.strip() for c in line_elements):
                # Skip empty lines
                continue

            if len(rows_preview) >= settings.MAX_CSV_IMPORT_ROWS:
                raise ValueError(f"CSV exceeds the {settings.MAX_CSV_IMPORT_ROWS} row limit.")

            row_errors: List[CSVRowValidationError] = []
            sanitized_raw: Dict[str, Any] = {}
            extra_values: List[str] = []

            # Match elements to header columns safely
            num_headers = len(clean_header)
            num_elements = len(line_elements)

            for i in range(num_headers):
                header_name = clean_header[i]
                val = line_elements[i] if i < num_elements else ""
                sanitized_raw[header_name] = val.strip()

            # Handle extra fields when line has more columns than header
            if num_elements > num_headers:
                extra_values = [v.strip() for v in line_elements[num_headers:] if v.strip()]
                if extra_values:
                    sanitized_raw["__extra_fields__"] = ", ".join(extra_values)
                    row_errors.append(
                        CSVRowValidationError(
                            field=None,
                            message=f"Row has {len(extra_values)} unexpected extra column(s): {', '.join(extra_values)}",
                        )
                    )

            # Extract fields using detected column mappings
            raw_date = sanitized_raw.get(detected_columns.get("date", ""), "")
            raw_amount = sanitized_raw.get(detected_columns.get("amount", ""), "")
            raw_desc = sanitized_raw.get(detected_columns.get("description", ""), "")
            raw_cat = sanitized_raw.get(detected_columns.get("category", ""), "")
            raw_type = sanitized_raw.get(detected_columns.get("type", ""), "")

            # 1. Parse Date
            parsed_date, date_err = cls.parse_date(raw_date)
            if date_err:
                row_errors.append(CSVRowValidationError(field="date", message=date_err))

            # 2. Parse Amount
            parsed_amount, implied_type, amount_err = cls.parse_amount(raw_amount)
            if amount_err:
                row_errors.append(CSVRowValidationError(field="amount", message=amount_err))

            # 3. Determine Type
            resolved_type: Optional[str] = None
            if raw_type:
                resolved_type = TRANSACTION_TYPE_MAP.get(raw_type.strip().lower())
                if resolved_type is None:
                    row_errors.append(
                        CSVRowValidationError(
                            field="type",
                            message=f"Invalid transaction type '{raw_type}'. Expected 'income' or 'expense'.",
                        )
                    )
            elif implied_type:
                resolved_type = implied_type
            else:
                resolved_type = "expense"

            # 4. Parse Description
            cleaned_desc = raw_desc.strip()
            if not cleaned_desc:
                row_errors.append(
                    CSVRowValidationError(field="description", message="Description cannot be empty.")
                )
            elif len(cleaned_desc) > 255:
                cleaned_desc = cleaned_desc[:255]

            # 5. Resolve Category
            category_obj = None
            category_id = None
            category_name = None
            if resolved_type:
                category_obj, cat_err = cls.resolve_category_for_row(
                    db, raw_cat, resolved_type, categories_cache
                )
                if cat_err:
                    row_errors.append(CSVRowValidationError(field="category", message=cat_err))
                elif category_obj:
                    category_id = category_obj.id
                    category_name = category_obj.name

            # Determine validity
            is_valid = len(row_errors) == 0

            # 6. Check duplicates (both within this batch and against database)
            is_duplicate = False
            if is_valid and parsed_date and parsed_amount and resolved_type and category_id:
                dedup_key = (parsed_date, parsed_amount, resolved_type, cleaned_desc, category_id)
                if dedup_key in seen_in_batch:
                    is_duplicate = True
                else:
                    seen_in_batch.add(dedup_key)
                    # Check DB
                    exists_in_db = (
                        db.query(Transaction.id)
                        .filter(
                            Transaction.date == parsed_date,
                            Transaction.amount == parsed_amount,
                            Transaction.type == resolved_type,
                            Transaction.description == cleaned_desc,
                            Transaction.category_id == category_id,
                        )
                        .first()
                    )
                    if exists_in_db:
                        is_duplicate = True

            rows_preview.append(
                CSVRowPreview(
                    row_number=row_index,
                    raw_data=sanitized_raw,
                    date=parsed_date,
                    amount=parsed_amount,
                    type=resolved_type,  # type: ignore[arg-type]
                    description=cleaned_desc if cleaned_desc else None,
                    category_id=category_id,
                    category_name=category_name,
                    is_duplicate=is_duplicate,
                    is_valid=is_valid,
                    validation_errors=row_errors,
                )
            )

        # Summarize counts
        total_rows = len(rows_preview)
        valid_rows = sum(1 for r in rows_preview if r.is_valid and not r.is_duplicate)
        duplicate_rows = sum(1 for r in rows_preview if r.is_duplicate)
        invalid_rows = sum(1 for r in rows_preview if not r.is_valid)

        import_id = str(uuid.uuid4())
        staged = StagedImport(
            user_id=db.info.get("user_id"),
            import_id=import_id,
            filename=filename,
            rows=rows_preview,
            detected_columns=detected_columns,
        )
        staged.workspace_user_id = db.info.get("scope_user_id")
        staging_storage.save(staged)

        return CSVPreviewResponse(
            import_id=import_id,
            filename=filename,
            total_rows=total_rows,
            valid_rows=valid_rows,
            duplicate_rows=duplicate_rows,
            invalid_rows=invalid_rows,
            detected_columns=detected_columns,
            rows=rows_preview,
            expires_in_seconds=3600,
        )

    @classmethod
    def confirm_import(
        cls,
        db: Session,
        payload: CSVConfirmRequest,
    ) -> CSVImportSummaryResponse:
        """Atomically inserts staged transactions into the database.

        Features:
        - Prevents double confirmation via lock and status transition.
        - Immediately rechecks duplicates against the DB to guard against race conditions.
        - Rolls back all insertions on database failure.
        """
        staged = staging_storage.get(payload.import_id)
        if (not staged or staged.user_id != db.info.get("user_id")
                or staged.workspace_user_id != db.info.get("scope_user_id")):
            raise ValueError(f"Import session '{payload.import_id}' not found or has expired.")

        with staged.lock:
            if not payload.skip_invalid and any(not row.is_valid for row in staged.rows):
                raise ValueError("Import contains invalid rows; correct them or enable skip_invalid.")
            if staged.status == "CONFIRMED":
                return CSVImportSummaryResponse(
                    import_id=payload.import_id,
                    status="already_confirmed",
                    total_processed=len(staged.rows),
                    imported_count=0,
                    skipped_duplicates_count=0,
                    failed_count=0,
                    errors=[{"message": f"Import session '{payload.import_id}' has already been confirmed."}],
                    imported_transaction_ids=[],
                )
            # Mark confirmed under lock
            staged.status = "CONFIRMED"

        imported_ids: List[int] = []
        errors: List[Dict[str, Any]] = []
        skipped_duplicates = 0
        failed_count = 0

        # Execute insertion inside an atomic transaction
        try:
            for row in staged.rows:
                if not row.is_valid:
                    failed_count += 1
                    errors.append({
                        "row_number": row.row_number,
                        "errors": [err.model_dump() for err in row.validation_errors],
                    })
                    continue

                # Recheck duplicate status directly against current database state
                db_dup = (
                    db.query(Transaction.id)
                    .filter(
                        Transaction.date == row.date,
                        Transaction.amount == row.amount,
                        Transaction.type == row.type,
                        Transaction.description == row.description,
                        Transaction.category_id == row.category_id,
                    )
                    .first()
                )

                if db_dup:
                    if payload.skip_duplicates:
                        skipped_duplicates += 1
                        continue
                    else:
                        failed_count += 1
                        errors.append({
                            "row_number": row.row_number,
                            "errors": [{"field": None, "message": "Transaction already exists in database."}],
                        })
                        continue

                # Create transaction model
                tx = Transaction(
                    amount=row.amount,
                    type=row.type,
                    description=row.description,
                    date=row.date,
                    category_id=row.category_id,
                    user_id=db.query(Category).filter(Category.id == row.category_id).one().user_id,
                )
                db.add(tx)
                db.flush()
                imported_ids.append(tx.id)

            db.commit()
            logger.info(
                f"Import session '{payload.import_id}' successfully confirmed: "
                f"{len(imported_ids)} inserted, {skipped_duplicates} duplicates skipped, {failed_count} failed."
            )

            return CSVImportSummaryResponse(
                import_id=payload.import_id,
                status="completed",
                total_processed=len(staged.rows),
                imported_count=len(imported_ids),
                skipped_duplicates_count=skipped_duplicates,
                failed_count=failed_count,
                errors=errors,
                imported_transaction_ids=imported_ids,
            )

        except Exception as exc:
            db.rollback()
            # Allow retry by resetting status if needed, or mark failed
            with staged.lock:
                staged.status = "PENDING"
            logger.error(
                f"Database error during confirmation of import '{payload.import_id}': {exc}",
                exc_info=True,
            )
            raise RuntimeError("Database error occurred while committing imported transactions.") from exc

    @classmethod
    def import_direct(
        cls,
        db: Session,
        content: str,
        filename: str,
        skip_duplicates: bool = True,
        skip_invalid: bool = True,
    ) -> CSVImportSummaryResponse:
        """Performs a direct, single-step import and commits atomically."""
        preview = cls.parse_and_preview(db, content, filename)
        confirm_payload = CSVConfirmRequest(
            import_id=preview.import_id,
            skip_duplicates=skip_duplicates,
            skip_invalid=skip_invalid,
        )
        return cls.confirm_import(db, confirm_payload)
