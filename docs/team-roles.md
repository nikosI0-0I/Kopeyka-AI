# Kopeyka AI — Team Roles & Ownership Matrix

This document defines the suggested division of responsibilities, directory ownership, and task dependencies for collaborative development on the **Kopeyka AI** group project for the Riga Technical University course *Adaptive Data Processing Systems (English)*.

---

## 1. Suggested Team Roles

| Role | Primary Focus | Key Responsibilities |
| :--- | :--- | :--- |
| **Backend Developer (API & Domain)** | Business logic, API routes, data validation | Implements services, schemas, and REST endpoints; manages CSV import parsing; integrates LLM clients. |
| **Frontend Developer (UI & UX)** | React components, UI state, API wiring | Builds user interface; connects React components to backend REST endpoints; handles form validation and error notifications. |
| **Database & DevOps Specialist** | Data persistence, migrations, deployments | Manages MySQL/MariaDB configuration, SQLAlchemy models, Alembic migrations, database connection pooling, and Docker containers. |
| **QA, Testing & Security Specialist** | Test coverage, security hardening, CI/CD | Writes unit, integration, and regression tests; verifies security constraints, prompt injection defenses, and input validations. |

---

## 2. Directory & Component Ownership Matrix

```
KopeykaAI/
├── backend/
│   ├── core/                       <-- Backend Lead & Security Specialist
│   ├── database/                   <-- Database & DevOps Specialist
│   ├── migrations/                 <-- Database & DevOps Specialist
│   ├── models/                     <-- Database & DevOps Specialist (with Backend Developer)
│   ├── routers/                    <-- Backend Developer
│   ├── schemas/                    <-- Backend Developer (shared with Frontend Developer)
│   ├── services/                   <-- Backend Developer
│   ├── tests/                      <-- QA & Testing Specialist (shared with all)
│   └── requirements.txt            <-- Backend Developer & DevOps Specialist
├── frontend/
│   ├── src/                        <-- Frontend Developer
│   ├── public/                     <-- Frontend Developer
│   └── package.json                <-- Frontend Developer
├── docs/                           <-- Whole Team
├── alembic.ini                     <-- Database & DevOps Specialist
└── pytest.ini                      <-- QA & Testing Specialist
```

### Detailed Ownership Breakdown

### 1. Backend Developer
- **Owned Paths:**
  - `backend/routers/`
  - `backend/services/`
  - `backend/schemas/`
  - `backend/core/`
- **Primary Duties:**
  - Author and maintain domain services (`TransactionService`, `BudgetService`, `AnalyticsService`, `AIService`, `CSVImportService`).
  - Maintain Pydantic schemas and ensure consistent error handling.
  - Integrate external LLM APIs and prompt construction.
  - Coordinate schema contracts with the Frontend Developer.

### 2. Frontend Developer
- **Owned Paths:**
  - `frontend/src/`
  - `frontend/public/`
  - `frontend/package.json`
  - `frontend/vite.config.js`
  - `frontend/.env.example`
- **Primary Duties:**
  - Replace local mock state in `frontend/src/App.jsx` with active REST API requests (`fetch` or `axios`) targeting `http://localhost:8000`.
  - Implement interactive UI views for:
    - Transaction table with filters, search, and pagination.
    - Budget visualization with progress bars (utilization percentage, over-budget alerts).
    - Analytics charts (income vs. expense bars, category breakdown pie/donut charts).
    - AI Assistant chat interface.
    - CSV upload dialog with preview table.
  - Maintain responsive layout, dark sidebar theme, and accessibility.

### 3. Database & DevOps Specialist
- **Owned Paths:**
  - `backend/models/`
  - `backend/database/`
  - `backend/migrations/`
  - `alembic.ini`
  - Future Docker files (`Dockerfile`, `docker-compose.yml`)
- **Primary Duties:**
  - Define table structures, indexes, and database constraints in SQLAlchemy.
  - Review and generate Alembic migrations (`alembic revision --autogenerate`).
  - Ensure database performance, connection pooling, and charset compatibility (`utf8mb4`).
  - Manage deployment containers and environment templates.

### 4. QA, Testing & Security Specialist
- **Owned Paths:**
  - `backend/tests/`
  - `pytest.ini`
- **Primary Duties:**
  - Write test suites for new features and regression tests for bug fixes.
  - Maintain separation between SQLite unit tests and live MySQL integration tests.
  - Audit input validation, rate limiting, and prompt injection defense barriers.
  - Ensure test pass rate remains at 100% across the repository.

---

## 3. Inter-Task Dependencies & Collaboration Workflow

```mermaid
flowchart TD
    subgraph Database["Database & DevOps"]
        M1["Model Definition\n(backend/models/)"] --> M2["Alembic Migration\n(alembic upgrade head)"]
        M2 --> M3["Category Seeding\n(seed_categories)"]
    end

    subgraph Backend["Backend Development"]
        M3 --> B1["Pydantic Schemas\n(backend/schemas/)"]
        B1 --> B2["Domain Services\n(backend/services/)"]
        B2 --> B3["REST Routers\n(backend/routers/)"]
    end

    subgraph QA["Testing & QA"]
        B3 --> Q1["Unit & API Tests\n(backend/tests/)"]
        Q1 --> Q2["MySQL Live Tests\n(test_mysql_live.py)"]
    end

    subgraph Frontend["Frontend Development"]
        B1 -.->|API Contract / Docs| F1["API Client Services\n(fetch / axios hooks)"]
        B3 --> F2["Component Wiring\n(Dashboard, Budgets, AI)"]
        F1 --> F2
    end
```

### Critical Dependency Rules
1. **Schema First:** The Backend Developer and Frontend Developer must agree on Pydantic schemas in `backend/schemas/` before the Frontend Developer starts wiring UI components.
2. **Migration Before Service:** The Database Specialist must apply Alembic migrations before the Backend Developer relies on new columns or tables in domain services.
3. **Tests Block Merging:** The QA Specialist (and peer reviewers) must verify that all 85+ tests pass (`pytest -v`) before any PR can be merged to `main`.
4. **No Direct Production Fallbacks:** Any developer working on database changes must test against real MySQL to ensure check constraints and foreign keys execute identically in production.
