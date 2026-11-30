> Multi-user update: business endpoints now require Bearer authentication and user ownership. See [authentication.md](authentication.md) and the root README for the current account, calendar, and deployment behavior.

# Kopeyka AI — Database Architecture & Schema Reference

This document provides a comprehensive technical reference for the Kopeyka AI database design, schema tables, column types, relationships, constraints, and migration procedures.

---

## 1. Database Overview & Technology

- **Database Engine:** MySQL 8.0+ / MariaDB 10.11+
- **Charset & Collation:** `utf8mb4` / `utf8mb4_unicode_ci`
- **Monetary Precision:** `DECIMAL(12, 2)` (represented in SQLAlchemy as `Numeric(12, 2)`) to eliminate floating-point rounding inaccuracies.
- **ORM:** SQLAlchemy 2.0 (mapped using `Mapped` and `mapped_column` type annotations).
- **Schema Migrations:** Managed strictly with Alembic.

---

## 2. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    categories ||--o{ transactions : "has (RESTRICT)"
    categories ||--o{ budgets : "has (CASCADE)"

    categories {
        int id PK "Auto Increment"
        varchar(100) name UK "Unique, Index"
        varchar(20) type "Check: 'income' or 'expense'"
        datetime created_at "Default: NOW()"
    }

    transactions {
        int id PK "Auto Increment"
        decimal(12_2) amount "Check: amount > 0"
        varchar(20) type "Check: 'income' or 'expense'"
        varchar(255) description "Narrative"
        date date "Index"
        int category_id FK "References categories(id) ON DELETE RESTRICT, Index"
        datetime created_at "Default: NOW()"
    }

    budgets {
        int id PK "Auto Increment"
        int category_id FK "References categories(id) ON DELETE CASCADE, Index"
        decimal(12_2) monthly_limit "Check: monthly_limit > 0"
        int month "Check: 1 <= month <= 12"
        int year "Check: 2000 <= year <= 2100"
        datetime created_at "Default: NOW()"
    }
```

---

## 3. Detailed Table Specifications

### A. Table: `categories`
Stores user-defined and standard classification buckets for income and expenses.

| Column | Type | Nullable | Default | Constraints / Index | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `id` | `INT` | No | Auto Increment | Primary Key | Unique category identifier |
| `name` | `VARCHAR(100)` | No | None | Unique, Index | Category name (e.g. "Food & Groceries") |
| `type` | `VARCHAR(20)` | No | None | Check Constraint | Must be either `'income'` or `'expense'` |
| `created_at` | `DATETIME(6)` | No | `func.now()` | None | Timestamp of category creation |

#### Constraints
- `check_category_type`: `CHECK (type IN ('income', 'expense'))`
- `uq_categories_name`: `UNIQUE (name)`

#### Relationships
- `transactions`: One-to-Many with `transactions`. Passive deletes enabled. Deletion of a category referenced by any transaction is blocked by database foreign key constraint.
- `budgets`: One-to-Many with `budgets`. Cascading deletion: deleting an expense category automatically removes all associated monthly budgets (`cascade="all, delete-orphan"`).

---

### B. Table: `transactions`
Records financial movements (incoming funds and outgoing expenses).

| Column | Type | Nullable | Default | Constraints / Index | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `id` | `INT` | No | Auto Increment | Primary Key | Unique transaction identifier |
| `amount` | `DECIMAL(12, 2)` | No | None | Check Constraint | Transaction value in EUR (must be positive) |
| `type` | `VARCHAR(20)` | No | None | Check Constraint | Must be either `'income'` or `'expense'` |
| `description` | `VARCHAR(255)` | No | None | None | Narrative or payee describing the event |
| `date` | `DATE` | No | None | Index | Date on which transaction occurred |
| `category_id` | `INT` | No | None | Foreign Key, Index | References `categories.id` |
| `created_at` | `DATETIME(6)` | No | `func.now()` | None | Record creation timestamp |

#### Constraints & Foreign Keys
- `check_transaction_type`: `CHECK (type IN ('income', 'expense'))`
- `check_positive_transaction_amount`: `CHECK (amount > 0)`
- Foreign Key: `fk_transactions_category_id` $\rightarrow$ `categories(id)` with `ON DELETE RESTRICT`.

---

### C. Table: `budgets`
Defines spending limits for expense categories for a designated month and year.

| Column | Type | Nullable | Default | Constraints / Index | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `id` | `INT` | No | Auto Increment | Primary Key | Unique budget identifier |
| `category_id` | `INT` | No | None | Foreign Key, Index | References `categories.id` |
| `monthly_limit` | `DECIMAL(12, 2)` | No | None | Check Constraint | Maximum planned spending in EUR |
| `month` | `INT` | No | None | Check Constraint | Calendar month number (`1` to `12`) |
| `year` | `INT` | No | None | Check Constraint | Calendar year (`2000` to `2100`) |
| `created_at` | `DATETIME(6)` | No | `func.now()` | None | Record creation timestamp |

#### Constraints & Foreign Keys
- `uq_budget_category_month_year`: `UNIQUE (category_id, month, year)` — Guarantees that each category has at most one budget per calendar month.
- `check_positive_monthly_limit`: `CHECK (monthly_limit > 0)`
- `check_valid_month`: `CHECK (month >= 1 AND month <= 12)`
- `check_valid_year`: `CHECK (year >= 2000 AND year <= 2100)`
- Foreign Key: `fk_budgets_category_id` $\rightarrow$ `categories(id)` with `ON DELETE CASCADE`.

#### Expense-Only Rule Validation
Budgets can **only be assigned to expense categories**. This business rule is enforced at three independent layers:
1. **Service Layer (`backend/services/budget_service.py`):** Rejects payload if `category.type != 'expense'`.
2. **SQLAlchemy Event Listeners (`backend/models/budget.py`):**
   ```python
   @event.listens_for(Budget, "before_insert")
   @event.listens_for(Budget, "before_update")
   def validate_budget_category_is_expense(mapper, connection, target: Budget):
       # Verifies that category.type == "expense", disallowing bypass through raw ORM assignment
   ```
3. **API Validation:** Returns HTTP 422 Unprocessable Content if an income category ID is submitted.

---

## 4. Default Seed Data

The application provides an idempotent seeding routine (`backend/database/seed.py`) invoked automatically on startup and during tests. If these categories already exist, the routine preserves them without duplicate creation:

| Category Name | Type | Purpose |
| :--- | :--- | :--- |
| **Food & Groceries** | `expense` | Supermarket purchases, food items |
| **Transport** | `expense` | Public transit, fuel, taxi, parking |
| **Utilities** | `expense` | Electricity, internet, heating, water |
| **Shopping** | `expense` | Clothing, electronics, household goods |
| **Entertainment** | `expense` | Cinema, dining out, hobbies, subscriptions |
| **Health & Medical** | `expense` | Pharmacy, doctor visits, health insurance |
| **Other Expense** | `expense` | Uncategorized expense fallback |
| **Salary** | `income` | Primary employment income |
| **Freelance** | `income` | Secondary gigs, contract projects |
| **Investments** | `income` | Dividends, capital gains, interest |
| **Other Income** | `income` | Gifts, miscellaneous income fallback |

---

## 5. Alembic Migrations

All schema modifications are tracked in `backend/migrations/versions/`.

### Migration Commands (Execute from repository root)

1. **Apply all pending migrations:**
   ```bash
   alembic upgrade head
   ```

2. **Check current applied revision:**
   ```bash
   alembic current
   ```

3. **View full migration history:**
   ```bash
   alembic history --verbose
   ```

4. **Roll back the most recent migration:**
   ```bash
   alembic downgrade -1
   ```

5. **Generate a new migration script following model changes:**
   ```bash
   alembic revision --autogenerate -m "add_table_or_field_name"
   ```

> [!IMPORTANT]
> Never manually edit table structures directly in MySQL without generating a corresponding Alembic migration script. This preserves reproducible environments across development, testing, and production.
