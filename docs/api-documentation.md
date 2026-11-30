> Multi-user update: business endpoints now require Bearer authentication and user ownership. See [authentication.md](authentication.md) and the root README for the current account, calendar, and deployment behavior.

# Kopeyka AI — REST API Reference Documentation

This document describes all endpoints provided by the Kopeyka AI FastAPI backend, including HTTP methods, URL parameters, request payloads, response structures, and HTTP status codes.

---

## 1. General API Conventions

- **Base URL:** `http://127.0.0.1:8000` (or `http://localhost:8000`)
- **Content-Type:** `application/json` (except file uploads which use `multipart/form-data`)
- **Interactive Documentation:**
  - Swagger UI: `http://127.0.0.1:8000/docs`
  - ReDoc: `http://127.0.0.1:8000/redoc`
  - OpenAPI Spec: `http://127.0.0.1:8000/openapi.json`
- **Authentication Status:** **Public / Open** (Authentication is scheduled for a future development phase; no auth tokens or headers currently required).
- **Date Format:** ISO 8601 extended date format: `YYYY-MM-DD` (e.g. `2026-11-20`).
- **Currency Format:** Floating-point numbers with 2 decimal places representing EUR.

---

## 2. Health & Readiness Probes

### `GET /`
Returns general application status and version.

- **Status Code:** `200 OK`
- **Response Example:**
  ```json
  {
    "message": "Kopeyka AI API is running!",
    "version": "0.2.0",
    "docs": "/docs"
  }
  ```

---

### `GET /health` & `GET /ready`
Probes database readiness using a live `SELECT 1` ping.

- **Status Codes:**
  - `200 OK` — Database connection active.
  - `503 Service Unavailable` — Database disconnected or unreachable.
- **Response Example (200 OK):**
  ```json
  {
    "status": "ready",
    "database": "connected",
    "version": "0.2.0"
  }
  ```
- **Response Example (503 Service Unavailable):**
  ```json
  {
    "status": "unhealthy",
    "database": "disconnected",
    "version": "0.2.0"
  }
  ```

---

## 3. Transactions API (`/transactions`)

### `POST /transactions`
Creates a new financial transaction.

- **Status Code:** `201 Created`
- **Canonical Request Body:**
  ```json
  {
    "amount": 48.50,
    "type": "expense",
    "description": "Weekly grocery shopping",
    "date": "2026-11-20",
    "category_id": 1
  }
  ```
- **Legacy Frontend Compatibility Request Body:**
  ```json
  {
    "name": "Weekly grocery shopping",
    "amount": -48.50,
    "category": "Food & Groceries",
    "date": "2026-11-20"
  }
  ```
  *(Negative amounts are automatically converted to positive amounts with `type: "expense"`; `name` is mapped to `description`).*
- **Response Body (`201 Created`):**
  ```json
  {
    "id": 1,
    "amount": 48.50,
    "type": "expense",
    "description": "Weekly grocery shopping",
    "date": "2026-11-20",
    "category_id": 1,
    "category": {
      "id": 1,
      "name": "Food & Groceries",
      "type": "expense"
    },
    "created_at": "2026-11-20T14:30:00Z"
  }
  ```

---

### `GET /transactions`
Retrieves transactions with filtering and pagination.

- **Query Parameters:**
  - `skip` (*int*, default: `0`): Pagination offset.
  - `limit` (*int*, default: `100`, max: `100`): Maximum records to return.
  - `type` (*str*, optional): Filter by `"income"` or `"expense"`.
  - `category_id` (*int*, optional): Filter by category ID.
  - `start_date` (*date*, optional): Lower date boundary (`YYYY-MM-DD`).
  - `end_date` (*date*, optional): Upper date boundary (`YYYY-MM-DD`).
- **Status Code:** `200 OK`
- **Response Example:**
  ```json
  [
    {
      "id": 1,
      "amount": 48.50,
      "type": "expense",
      "description": "Weekly grocery shopping",
      "date": "2026-11-20",
      "category_id": 1,
      "category": {
        "id": 1,
        "name": "Food & Groceries",
        "type": "expense"
      },
      "created_at": "2026-11-20T14:30:00Z"
    }
  ]
  ```

---

### `GET /transactions/{id}`
Retrieves a single transaction by its primary key ID.

- **Status Codes:**
  - `200 OK` — Transaction found.
  - `404 Not Found` — Transaction does not exist.

---

### `PUT /transactions/{id}`
Updates an existing transaction (supports partial updates).

- **Request Body (all fields optional):**
  ```json
  {
    "amount": 52.00,
    "description": "Updated grocery total"
  }
  ```
- **Status Codes:**
  - `200 OK` — Updated successfully.
  - `404 Not Found` — Transaction does not exist.

---

### `DELETE /transactions/{id}`
Deletes a transaction record.

- **Status Codes:**
  - `204 No Content` — Deleted successfully.
  - `404 Not Found` — Transaction does not exist.

---

## 4. Categories API (`/categories`)

### `POST /categories`
Creates a new financial category.

- **Status Code:** `201 Created`
- **Request Body:**
  ```json
  {
    "name": "Gym & Fitness",
    "type": "expense"
  }
  ```
- **Status Codes:**
  - `201 Created` — Category created.
  - `400 Bad Request` — Category with this name already exists.

---

### `GET /categories`
Retrieves all categories.

- **Query Parameters:**
  - `type` (*str*, optional): Filter by `"income"` or `"expense"`.
- **Status Code:** `200 OK`

---

### `GET /categories/{id}`
Retrieves a category by ID.

- **Status Codes:**
  - `200 OK` — Found.
  - `404 Not Found` — Does not exist.

---

### `PUT /categories/{id}`
Updates category name or type.

- **Status Code:** `200 OK`

---

### `DELETE /categories/{id}`
Deletes a category.

- **Status Codes:**
  - `204 No Content` — Category deleted.
  - `400 Bad Request` — Cannot delete: Category is referenced by existing transactions (referential integrity check).
  - `404 Not Found` — Category does not exist.

---

## 5. Budgets API (`/budgets`)

### `POST /budgets`
Creates a monthly budget for an expense category.

- **Status Code:** `201 Created`
- **Request Body:**
  ```json
  {
    "category_id": 1,
    "monthly_limit": 500.00,
    "month": 11,
    "year": 2026
  }
  ```
- **Validation Rules:**
  - Category must be an `expense` category (HTTP 422 if income category).
  - `monthly_limit > 0`.
  - Exactly one budget per category/month/year (HTTP 400 if duplicate).
- **Response Body (`201 Created`):**
  ```json
  {
    "id": 1,
    "category_id": 1,
    "monthly_limit": 500.00,
    "month": 11,
    "year": 2026,
    "spent": 145.50,
    "remaining": 354.50,
    "utilization_percentage": 29.1,
    "is_over_budget": false,
    "category": {
      "id": 1,
      "name": "Food & Groceries",
      "type": "expense"
    },
    "created_at": "2026-11-01T10:00:00Z"
  }
  ```

---

### `GET /budgets`
Retrieves budgets with real-time calculated spending statistics.

- **Query Parameters:**
  - `month` (*int*, optional): Filter by month (`1`-`12`).
  - `year` (*int*, optional): Filter by year (e.g. `2026`).
  - `category_id` (*int*, optional): Filter by category.
- **Status Code:** `200 OK`

---

### `GET /budgets/{id}`
Retrieves a single budget with dynamic calculations.

---

### `PUT /budgets/{id}`
Updates monthly limit or period.

---

### `DELETE /budgets/{id}`
Deletes a budget.

- **Status Code:** `204 No Content`

---

## 6. Financial Analytics API (`/analytics`)

### `GET /analytics/overview`
High-level summary of all transactions or an optional date range.

- **Query Parameters:**
  - `start_date` (*date*, optional)
  - `end_date` (*date*, optional)
- **Response Example (`200 OK`):**
  ```json
  {
    "total_income": 3200.00,
    "total_expenses": 1450.50,
    "balance": 1749.50,
    "savings_rate": 54.67,
    "start_date": null,
    "end_date": null
  }
  ```

---

### `GET /analytics/monthly-summary`
Aggregated income, expense, and transaction count for a calendar month.

- **Query Parameters:**
  - `month` (*int*, required): Month (`1`-`12`).
  - `year` (*int*, required): Year (e.g. `2026`).
- **Response Example (`200 OK`):**
  ```json
  {
    "month": 11,
    "year": 2026,
    "total_income": 2500.00,
    "total_expenses": 950.00,
    "balance": 1550.00,
    "transaction_count": 18
  }
  ```

---

### `GET /analytics/category-breakdown`
Spending or income broken down by category with relative percentages.

- **Query Parameters:**
  - `month` (*int*, required)
  - `year` (*int*, required)
  - `type` (*str*, default: `"expense"`): `"expense"` or `"income"`.
- **Response Example (`200 OK`):**
  ```json
  {
    "month": 11,
    "year": 2026,
    "type": "expense",
    "total_amount": 950.00,
    "categories": [
      {
        "category_id": 1,
        "category_name": "Food & Groceries",
        "amount": 450.00,
        "percentage": 47.37
      },
      {
        "category_id": 2,
        "category_name": "Transport",
        "amount": 120.00,
        "percentage": 12.63
      }
    ]
  }
  ```

---

### `GET /analytics/monthly-trends`
Chronological multi-month financial metrics.

- **Query Parameters:**
  - `months` (*int*, default: `6`, range: `1`-`24`): Number of historical months.
- **Response Example (`200 OK`):**
  ```json
  {
    "months_requested": 6,
    "trends": [
      {
        "month": 6,
        "year": 2026,
        "total_income": 2500.00,
        "total_expenses": 1100.00,
        "balance": 1400.00
      }
    ]
  }
  ```

---

### `GET /analytics/top-expenses`
Ranked largest individual expense transactions for a specific month.

- **Query Parameters:**
  - `month` (*int*, required)
  - `year` (*int*, required)
  - `limit` (*int*, default: `5`, range: `1`-`50`)
- **Response Example (`200 OK`):**
  ```json
  {
    "month": 11,
    "year": 2026,
    "limit": 5,
    "expenses": [
      {
        "id": 42,
        "amount": 420.00,
        "description": "Monthly rent payment",
        "date": "2026-11-01",
        "category_id": 3,
        "category_name": "Utilities"
      }
    ]
  }
  ```

---

### `GET /analytics/comparison`
Month-over-month comparative delta metrics against the preceding calendar month.

- **Query Parameters:**
  - `month` (*int*, required)
  - `year` (*int*, required)
- **Response Example (`200 OK`):**
  ```json
  {
    "current_period": {
      "month": 11,
      "year": 2026,
      "total_income": 2500.00,
      "total_expenses": 950.00,
      "balance": 1550.00
    },
    "previous_period": {
      "month": 10,
      "year": 2026,
      "total_income": 2400.00,
      "total_expenses": 1200.00,
      "balance": 1200.00
    },
    "income_change": {
      "absolute": 100.00,
      "percentage": 4.17
    },
    "expense_change": {
      "absolute": -250.00,
      "percentage": -20.83
    },
    "balance_change": {
      "absolute": 350.00,
      "percentage": 29.17
    }
  }
  ```

---

## 7. AI Financial Assistant API (`/ai` & `/assistant`)

### `POST /ai/chat` (Alias: `POST /assistant/chat`)
Submits a natural language financial question. Answers are grounded in verified database metrics.

- **Status Code:** `200 OK`
- **Request Body:**
  ```json
  {
    "message": "How much have I spent on groceries this month, and am I close to my budget?"
  }
  ```
- **Response Body (`200 OK`):**
  ```json
  {
    "answer": "This month (November 2026), you have spent €145.50 on Food & Groceries out of your €500.00 monthly budget. You have €354.50 remaining (29.1% utilization) and are comfortably within your budget.",
    "context_used": true,
    "context_summary": {
      "current_month": "2026-11",
      "total_income": 2500.00,
      "total_expenses": 950.00,
      "current_balance": 1550.00,
      "budgets_tracked": 3
    },
    "disclaimer": "This analysis is generated by an AI assistant for informational purposes based on your recorded transactions and does not constitute formal financial advice."
  }
  ```
- **Error Status Codes:**
  - `400 Bad Request` — Empty or whitespace message.
  - `422 Unprocessable Content` — Prompt injection detected or invalid schema.
  - `429 Too Many Requests` — LLM quota / rate limit exceeded.
  - `502 Bad Gateway` — External LLM provider unreachable.
  - `503 Service Unavailable` — `LLM_API_KEY` not configured in `.env`.
  - `504 Gateway Timeout` — LLM provider call exceeded timeout limit.

---

## 8. CSV Transaction Import API (`/imports` & `/transactions`)

### `POST /imports/csv/preview`
Uploads a CSV file to validate structure, detect columns, flag duplicates, and preview parsed rows.

- **Content-Type:** `multipart/form-data`
- **Form Field:** `file` (File binary, max 5 MB)
- **Response Example (`200 OK`):**
  ```json
  {
    "import_id": "8d3e6a4b-1234-5678-abcd-ef0123456789",
    "filename": "november_transactions.csv",
    "total_rows": 25,
    "valid_rows": 23,
    "duplicate_rows": 1,
    "invalid_rows": 1,
    "detected_columns": {
      "date": "Posting_Date",
      "amount": "Sum",
      "description": "Details",
      "category": "Kategorija"
    },
    "rows": [
      {
        "row_number": 2,
        "date": "2026-11-20",
        "amount": 45.50,
        "type": "expense",
        "description": "Supermarket purchase",
        "category_id": 1,
        "category_name": "Food & Groceries",
        "is_duplicate": false,
        "is_valid": true,
        "validation_errors": []
      }
    ],
    "expires_in_seconds": 3600
  }
  ```

---

### `POST /imports/csv/confirm`
Atomically commits previously previewed rows to the database.

- **Request Body:**
  ```json
  {
    "import_id": "8d3e6a4b-1234-5678-abcd-ef0123456789",
    "skip_duplicates": true,
    "skip_invalid": true
  }
  ```
- **Response Body (`200 OK`):**
  ```json
  {
    "import_id": "8d3e6a4b-1234-5678-abcd-ef0123456789",
    "status": "completed",
    "total_processed": 25,
    "imported_count": 23,
    "skipped_duplicates_count": 1,
    "failed_count": 1,
    "errors": [],
    "imported_transaction_ids": [101, 102, 103]
  }
  ```
- **Status Codes:**
  - `200 OK` — Import completed or already confirmed.
  - `400 Bad Request` — Malformed request.
  - `404 Not Found` — Staged `import_id` not found or expired.

---

### `POST /transactions/import`
Single-step convenience endpoint: uploads, validates, and immediately imports CSV transactions in one atomic transaction.

- **Content-Type:** `multipart/form-data`
- **Form Field:** `file` (File binary)
- **Query Parameter:** `skip_duplicates` (*bool*, default: `true`)
- **Status Code:** `200 OK`
- **Response:** Returns `CSVImportSummaryResponse`.

---

### `GET /imports/{import_id}`
Retrieves session metadata for a staged import ID.

- **Status Code:** `200 OK` (or `404 Not Found`).
