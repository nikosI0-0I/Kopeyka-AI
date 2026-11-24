# Kopeyka AI

> **Adaptive Personal Finance Management with Integrated AI Assistant**
> Developed as a group project for the Riga Technical University (RTU) course *Adaptive Data Processing Systems (English)*, Academic Year 26/27-R.

---

## 1. Project Overview

**Kopeyka AI** is a personal finance management web application designed to help individuals take control of their financial lives, track income and expenses, monitor category budgets, and analyze spending patterns with the guidance of an integrated AI assistant.

The project directly addresses three core financial problems:

1. **Lack of visibility into spending:** Transactions are often fragmented across multiple accounts, receipts, a
nd cash payments.

2. **Uncertainty about available funds:** Users struggle to calculate safe-to-spend allowances after accounting for fixed obligations.

3. **Missed financial goals and stress:** Absence of timely alerts, trend insights, and intelligent budgeting leads to overspending.

---

## 2. Technology Stack

### Backend


- **Language & Runtime:** Python 3.12+
- **Web Framework:** [FastAPI](https://fastapi.tiangolo.com/) (REST API with automatic OpenAPI / Swagger generation)

- **ASGI Server:** [Uvicorn](https://www.uvicorn.org/)

- **Data Validation & Settings:** [Pydantic v2](https://docs.pydantic.dev/) and `pydantic-settings`

- **ORM & Database Toolkit:** [SQLAlchemy 2.0](https://www.sqlalchemy.org/)

- **Database Migrations:** [Alembic](https://alembic.sqlalchemy.org/)

- **MySQL Driver:** `PyMySQL` with `cryptography`

- **HTTP Client:** [HTTPX](https://www.python-httpx.org/) (for asynchronous / synchronous external LLM communication)

- **Automated Testing:** [pytest](https://docs.pytest.org/) with `StaticPool` SQLite and live MySQL fixtures

### Database

- **Primary Production Database:** MySQL 8.0+ / MariaDB 10.11+

- **Dialect Precision:** `DECIMAL(12, 2)` for all monetary calculations

- **Test Database:** In-memory SQLite with foreign key enforcement and explicit opt-in local fallback

### AI & LLM Integration

- **Default LLM Provider:** Google Gemini API (`gemini-1.5-flash`) via direct REST endpoint using secure HTTP header authentication (`x-goog-api-key`)

- **Alternative Providers:** Pluggable OpenAI-compatible APIs (Groq, OpenAI, or local Ollama endpoints)

### Frontend

- **Framework:** [React 19](https://react.dev/)

- **Build Tool & Dev Server:** [Vite](https://vite.dev/)

- **Linter:** [Oxlint](https://oxc.rs/)

- **Styling:** Custom CSS with dark sidebar and workspace dashboard layout

---

## 3. Implemented Features

### Backend Capabilities (Phases 1–7.1 Complete)

- **Modular Architecture:** Layered organization separating models, schemas, database connections, domain services, and API routers.

- **Transaction CRUD (`/transactions`):**

  - Create, read, update (partial), and delete income and expense transactions.

  - Multi-criteria filtering by transaction type (`income`/`expense`), category ID, and date range (`start_date`, `end_date`).

  - Pagination via `skip` and `limit`.

  - Full backward-compatibility translation layer for legacy frontend payloads (mapping `name` $\leftrightarrow$ `description` and signed numbers $\leftrightarrow$ `amount` + `type`).

- **Category Management (`/categories`):**

  - Full CRUD for income and expense categories.

  - Enforced unique category names and database check constraints.

  - Referential integrity: deletion of categories with attached transactions is strictly blocked with HTTP 400.

  - Idempotent database seeding for 11 standard default categories on initial bootstrap.

- **Budget Management & Tracking (`/budgets`):**

  - Create, read, update, and delete monthly budgets.

  - Strict rule: Budgets can only be assigned to expense categories (enforced both at the service layer and via SQLAlchemy ORM event listeners).

  - Uniqueness constraint: exactly one budget per category, month, and year `(category_id, month, year)`.

  - Real-time dynamic spending calculations returned in responses: `spent`, `remaining`, `utilization_percentage`, and boolean `is_over_budget`.

- **Financial Analytics & Reporting (`/analytics`):**

  - `/analytics/overview`: Total income, expenses, current net balance, and savings rate.

  - `/analytics/monthly-summary`: Monthly aggregates and transaction counts for any given month/year.

  - `/analytics/category-breakdown`: Spending/income distribution by category with percentage allocations.

  - `/analytics/monthly-trends`: Multi-month historical trends (configurable `months` parameter).

  - `/analytics/top-expenses`: Ranked largest transactions for a given month/year with category details.

  - `/analytics/comparison`: Month-over-month comparative delta metrics (absolute and percentage changes).

- **AI Financial Assistant (`/ai/chat` & `/assistant/chat`):**

  - Financial domain query answering using verified database metrics (injected via `<financial_context>` delimiters).

  - Security-hardened prompt injection defense treating user queries as untrusted input (`<user_query>` delimiters).

  - Configurable providers (Gemini, OpenAI, Groq) with secure header authentication (`x-goog-api-key`).

- **CSV Transaction Import (`/imports/csv` & `/transactions/import`):**

  - Resilient two-stage import (`POST /imports/csv/preview` $\rightarrow$ `POST /imports/csv/confirm`) and direct single-step import (`POST /transactions/import`).

  - Resilient CSV parsing: gracefully handles extra/missing columns, malformed dates, and non-numeric rows without aborting valid rows.

  - European format support: handles comma decimal separators (`12,50`), thousands separators (`1.250,50`), currency symbols (`€`, `$`, `£`), and signed amounts.

  - Header synonym detection (`date`/`Posting_Date`, `amount`/`Sum`, `description`/`Details`, `category`/`Kategorija`, `type`/`Direction`).

  - Immediate pre-commit duplicate re-checking against database to eliminate race conditions.

  - Double-confirmation prevention and atomic database rollback on insertion errors.

  - 5 MB streaming upload size limit to prevent memory exhaustion attacks.

- **Service Readiness Probing (`/health` & `/ready`):**

  - Probes live database connectivity via `SELECT 1` ping.

  - Returns HTTP 200 when ready, HTTP 503 Service Unavailable when the database is offline (without leaking internal credentials or stack traces).

### Frontend Prototype

- Interactive single-page application shell featuring:

  - Sidebar navigation: **Dashboard**, **Transactions**, **Budgets**, and **AI Assistant**.

  - Local state prototypes for transaction listing, manual entry modal, weekly spending visualization, and an AI chat query box.

  - *(Note: Frontend currently operates on local component state and is prepared for backend API wiring).*

---

## 4. Repository Structure

```

KopeykaAI/

├── backend/                        # Python FastAPI Backend

│   ├── core/                       # Core configuration and LLM clients

│   │   ├── config.py               # Pydantic Settings and environment validation

│   │   └── llm_client.py           # Google Gemini and OpenAI-compatible client

│   ├── database/                   # Database engine, session lifecycle, and seeding

│   │   ├── base.py                 # SQLAlchemy Declarative Base

│   │   ├── connection.py           # Engine initialization, get_db session dependency

│   │   └── seed.py                 # Idempotent standard category seeder

│   ├── migrations/                 # Alembic database migration environment

│   │   ├── versions/               # Migration revision scripts

│   │   │   └── 242d8672b9ad_initial_schema_categories_transactions_.py

│   │   ├── env.py                  # Alembic runtime environment

│   │   └── script.py.mako          # Migration template

│   ├── models/                     # SQLAlchemy ORM database models

│   │   ├── category.py             # Category model

│   │   ├── transaction.py          # Transaction model (DECIMAL(12,2), check constraints)

│   │   └── budget.py               # Budget model (unique constraint, expense-only check)

│   ├── routers/                    # FastAPI REST API route controllers

│   │   ├── transactions.py         # /transactions endpoints

│   │   ├── categories.py           # /categories endpoints

│   │   ├── budgets.py              # /budgets endpoints

│   │   ├── analytics.py            # /analytics endpoints

│   │   ├── ai.py                   # /ai/chat and /assistant/chat endpoints

│   │   └── imports.py              # /imports/csv and /transactions/import endpoints

│   ├── schemas/                    # Pydantic v2 validation & serialization schemas

│   │   ├── transaction.py          # Transaction request/response schemas

│   │   ├── category.py             # Category request/response schemas

│   │   ├── budget.py               # Budget request/response schemas

│   │   ├── analytics.py            # Analytics metric response schemas

│   │   ├── ai.py                   # AI Assistant request/response schemas

│   │   └── csv_import.py           # CSV import preview and confirmation schemas

│   ├── services/                   # Business logic and domain services

│   │   ├── transaction_service.py  # Transaction querying, filtering, and CRUD

│   │   ├── category_service.py     # Category CRUD and deletion constraint checks

│   │   ├── budget_service.py       # Budget CRUD, calculations, and expense validations

│   │   ├── analytics_service.py    # Analytics aggregations, breakdowns, and deltas

│   │   ├── financial_context_service.py # Verified DB metric extraction for LLM

│   │   ├── ai_service.py           # Prompt assembly and LLM orchestration

│   │   └── csv_import_service.py   # Resilient CSV parsing, staging, and import

│   ├── tests/                      # Automated test suite (85 tests)

│   │   ├── test_transactions_api.py

│   │   ├── test_categories_and_budgets_api.py

│   │   ├── test_analytics_api.py

│   │   ├── test_ai_assistant.py

│   │   ├── test_csv_import.py

│   │   ├── test_database.py

│   │   ├── test_mysql_live.py

│   │   ├── test_verification_phase2.py

│   │   └── test_real_llm_integration.py

│   ├── utils/                      # Helper utilities

│   ├── .env.example                # Backend environment configuration template

│   ├── main.py                     # FastAPI application entrypoint and lifespan hook

│   └── requirements.txt            # Python backend package dependencies

│

├── frontend/                       # React 19 Frontend

│   ├── public/                     # Static web assets

│   ├── src/                        # React source components

│   │   ├── App.jsx                 # Main application dashboard and navigation shell

│   │   ├── App.css                 # Application styling

│   │   ├── main.jsx                # React DOM root entrypoint

│   │   └── index.css               # Global base styles

│   ├── .env.example                # Frontend environment template (VITE_API_URL)

│   ├── index.html                  # HTML5 page template

│   ├── package.json                # NPM package definitions and scripts

│   └── vite.config.js              # Vite configuration

│

├── docs/                           # Project technical documentation

│   ├── architecture.md             # System architecture & data flow diagrams

│   ├── database.md                 # Schema definitions, tables, constraints, migrations

│   ├── api-documentation.md        # Complete REST API reference with payload examples

│   └── team-roles.md               # Team member responsibilities & ownership map

│

├── alembic.ini                     # Root Alembic migration configuration

├── pytest.ini                      # Pytest configuration and marker declarations

├── CONTRIBUTING.md                 # Team contribution guidelines, branching & PR workflow

├── .gitignore                      # Git exclusion rules

└── README.md                       # Root project documentation

```

---

## 5. Getting Started & Installation

### Prerequisites

- **Python:** 3.12 or newer

- **Node.js:** 20.x or newer (and `npm`)

- **Database:** MySQL 8.0+ or MariaDB 10.11+ (local or containerized)

- **Git**

---

### Step 1: Database Setup

1. Start your local MySQL server (default port `3306`).

2. Log in and create the database:

   ```sql

   CREATE DATABASE kopeyka_ai CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

   ```

---

### Step 2: Backend Installation and Startup

1. Open a terminal and navigate to the project root:

   ```bash

   cd KopeykaAI

   ```

2. Create a virtual environment and activate it:

   - **Windows (PowerShell):**

     ```powershell

     python -m venv backend/.venv

     .\backend\.venv\Scripts\Activate.ps1

     ```

   - **macOS / Linux:**

     ```bash

     python3 -m venv backend/.venv

     source backend/.venv/bin/activate

     ```

3. Install required Python packages:

   ```bash

   pip install -r backend/requirements.txt

   ```

4. Configure backend environment:

   ```bash

   cp backend/.env.example backend/.env

   ```

   Edit `backend/.env` to configure your database credentials and optional LLM key:

   ```ini

   DB_USER=root

   DB_PASSWORD=your_password

   DB_NAME=kopeyka_ai

   DATABASE_URL=mysql+pymysql://root:your_password@127.0.0.1:3306/kopeyka_ai

   USE_SQLITE_FALLBACK=False

   LLM_API_KEY=your_gemini_api_key_here

   ```

5. Run database migrations and seed default categories:

   ```bash

   alembic upgrade head

   ```

6. Start the FastAPI development server:

   ```bash

   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

   ```

   The backend API will be running at `http://127.0.0.1:8000`.

---

### Step 3: Frontend Installation and Startup

1. Open a separate terminal window and navigate to the frontend directory:

   ```bash

   cd KopeykaAI/frontend

   ```

2. Configure frontend environment:

   ```bash

   cp .env.example .env

   ```

3. Install Node.js dependencies:

   ```bash

   npm install

   ```

4. Start the Vite development server:

   ```bash

   npm run dev

   ```

   The frontend application will be running at `http://localhost:5173`.

---

## 6. Running Automated Tests

The backend test suite contains **85 automated tests** covering database constraints, API endpoints, error handling, analytics calculations, CSV parsing resilience, and AI prompt injection defenses.

Run tests from the repository root with the backend virtual environment active:

### 1. Run SQLite Unit & API Tests (Default offline suite)

```bash

pytest -m "not mysql" -v

```

*Executes 81 unit and API tests against an isolated, fast in-memory SQLite database.*

### 2. Run Live MySQL Integration Tests

```bash

pytest -m mysql -v

```

*Executes tests against the real MySQL server configured in `DATABASE_URL`.*

### 3. Run the Complete Test Suite

```bash

pytest -v

```

---

## 7. API Documentation

FastAPI automatically generates interactive, executable documentation:

- **Interactive Swagger UI:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

- **ReDoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

- **OpenAPI Schema (JSON):** [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

For detailed manual request and response payload documentation, refer to [docs/api-documentation.md](file:///c:/Users/nihat/KopeykaAI/docs/api-documentation.md).

---

## 8. Current Limitations & Future Roadmap

To ensure transparency across the development team, the current state of features is documented below:

| Feature Area | Current Status | Planned Next Steps |

| :--- | :--- | :--- |

| **Frontend-Backend Link** | Frontend UI prototype with local React state. | Connect React components to FastAPI endpoints via standard `fetch`/`axios` client hooks. |

| **Authentication & Users** | Single-workspace model; endpoints are currently public. | Implement JWT user authentication, password hashing, and user-isolated multi-tenancy. |

| **CSV Staging Storage** | Thread-safe in-memory staging with 1-hour TTL. | Migrate staged import storage to a dedicated MySQL staging table or Redis for multi-worker deployments. |

| **Live LLM External Key** | Tested with comprehensive mock suite; 2 live integration tests skip when `LLM_API_KEY` is unset. | Supply a live Gemini API key in production `.env` to activate external query execution. |

---

## 9. Contributing & Team Guidelines

Please read [CONTRIBUTING.md](file:///c:/Users/nihat/KopeykaAI/CONTRIBUTING.md) for details on our code style, Git branching conventions, Pull Request workflow, and automated test requirements before submitting any changes.