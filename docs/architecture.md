> Multi-user update: business endpoints now require Bearer authentication and user ownership. See [authentication.md](authentication.md) and the root README for the current account, calendar, and deployment behavior.

# Kopeyka AI — System Architecture



This document details the system design, layered software architecture, component relationships, and data flows of the **Kopeyka AI** personal finance platform.



---



## 1. High-Level System Overview



Kopeyka AI is structured as a client-server web application with a decoupled Single-Page Application (SPA) frontend, a modular RESTful backend, a relational database, and an external Large Language Model integration for financial advisory features.



```mermaid

flowchart LR

    User([End User]) <--> Frontend["React 19 Frontend\n(Vite / SPA)"]

    Frontend <-->|JSON over HTTP / REST| Backend["FastAPI Backend\n(Python 3.12+)"]

    Backend <-->|SQLAlchemy 2.0 / PyMySQL| DB[("MySQL / MariaDB Database\n(Port 3306)")]

    Backend <-->|HTTPS / x-goog-api-key| LLM["External LLM Provider\n(Google Gemini API)"]

```



---



## 2. Backend Architecture



The backend follows a strict **Layered Architecture** with unidirectional dependencies:



```mermaid

flowchart TD

    Client["Client / Frontend"] --> Router["API Routers (backend/routers/)"]

    Router --> Schema["Request/Response Schemas (backend/schemas/)"]

    Router --> Service["Domain Services (backend/services/)"]

    Service --> Model["SQLAlchemy Models (backend/models/)"]

    Service --> DBConn["Database Connection & Sessions (backend/database/)"]

    Service --> LLMClient["LLM Client (backend/core/llm_client.py)"]

    DBConn --> MySQL[("MySQL Database")]

```



### Layer Breakdown



1. **Routing Layer (`backend/routers/`):**

   - Defines HTTP endpoints, URL prefixes, tags, status codes, and dependencies.

   - Responsible strictly for HTTP protocol concerns: extracting query parameters, headers, file uploads, and payload validation.

   - Defers all business logic, data persistence, and calculations to the service layer.

   - Modules: `transactions.py`, `categories.py`, `budgets.py`, `analytics.py`, `ai.py`, `imports.py`.



2. **Schema Layer (`backend/schemas/`):**

   - Built on **Pydantic v2** (`BaseModel`).

   - Validates incoming request payloads (e.g. positive monetary amounts, valid dates, non-empty narratives, allowed enums).

   - Reconciles legacy client payloads (e.g. adapting `name` to `description` and signed amounts to `amount` + `type`).

   - Serializes outgoing data into strict, documented JSON shapes.



3. **Domain Service Layer (`backend/services/`):**

   - Contains pure business logic, calculations, and domain rules.

   - Examples:

     - `TransactionService`: Resolving categories, executing transactional inserts/updates, paginated filtering.

     - `BudgetService`: Validating expense-only rules, computing real-time `spent`, `remaining`, `utilization_percentage`, and `is_over_budget`.

     - `AnalyticsService`: Calculating income/expense aggregations, month-over-month deltas, category percentage breakdowns, and trends.

     - `FinancialContextService`: Extracting verified, SQL-computed financial metrics to feed into LLM prompts.

     - `AIService`: Assembling system instructions, applying prompt injection security delimiters, calling the LLM client, and formatting responses.

     - `CSVImportService`: Streaming upload validation, resilient parsing, column mapping, duplicate detection, and staged confirmation.



4. **Persistence & Data Modeling Layer (`backend/models/` & `backend/database/`):**

   - **SQLAlchemy 2.0 ORM:** Declarative models mapping Python classes to MySQL tables.

   - Enforces database check constraints (`amount > 0`, `type IN ('income', 'expense')`, month `1-12`, year `2000-2100`).

   - Manages relationship mappings with foreign key constraints (`ON DELETE RESTRICT` for transactions, `ON DELETE CASCADE` for budgets).

   - **Session Lifecycle (`connection.py`):** Provides a per-request database session generator (`get_db`) that commits deliberately within operations and rolls back automatically upon unhandled exceptions.



5. **Core & Infrastructure (`backend/core/`):**

   - `config.py`: Environment variable loading via `pydantic-settings`. Enforces strict production rules (e.g., forbidding SQLite fallback or default passwords in production).

   - `llm_client.py`: Pluggable HTTP client communicating with Google Gemini (via `x-goog-api-key` header) or OpenAI/Groq compatible REST endpoints.



---



## 3. Frontend Architecture



The frontend is a lightweight Single-Page Application built with **React 19** and **Vite**:



```mermaid

flowchart TD

    indexHTML["index.html"] --> mainJSX["src/main.jsx (Root Entrypoint)"]

    mainJSX --> AppJSX["src/App.jsx (Application Shell)"]

    AppJSX --> Sidebar["Sidebar Navigation Component"]

    AppJSX --> Topbar["Topbar & User Profile"]

    AppJSX --> Pages["Workspace Views"]

    Pages --> Dash["Dashboard View"]

    Pages --> Tx["Transactions View"]

    Pages --> Bud["Budgets View"]

    Pages --> AI["AI Assistant View"]

```



### Component Structure



- `src/App.jsx`: Main shell managing top-level navigation state (`activePage: "Dashboard" | "Transactions" | "Budgets" | "AI Assistant"`).

- `src/App.css`: Modern visual theme featuring a dark sidebar (`#0f172a`), clean card surfaces (`#ffffff`), and consistent typography.

- Prototype State: Currently maintains simulated transactions and spending data locally, designed to be connected to the backend REST API via standard hooks.



---



## 4. Key Data Flows



### A. Transaction Creation & Legacy Compatibility Flow



```mermaid

sequenceDiagram

    autonumber

    actor User

    participant Frontend as React Frontend

    participant Router as /transactions (Router)

    participant Schema as TransactionCreate (Schema)

    participant Service as TransactionService

    participant DB as MySQL Database



    User->>Frontend: Enters transaction (name, amount, category, date)

    Frontend->>Router: POST /transactions (JSON payload)

    Router->>Schema: Validate & Reconcile Input

    Note over Schema: Reconciles 'name' -> 'description'<br/>and signed amounts -> amount + type

    Schema-->>Router: Validated TransactionCreate object

    Router->>Service: create_transaction(db, payload)

    Service->>DB: Query Category by ID / Name

    DB-->>Service: Category record

    Service->>DB: INSERT into transactions (amount, type, description, date, category_id)

    Service->>DB: COMMIT transaction

    DB-->>Service: Persisted Transaction record (with generated id)

    Service-->>Router: Transaction ORM Model

    Router-->>Frontend: HTTP 201 Created (TransactionResponse JSON)

    Frontend-->>User: Updates transaction table UI

```



---



### B. AI Financial Assistant Query Flow



```mermaid

sequenceDiagram

    autonumber

    actor User

    participant Frontend as React Frontend

    participant Router as /ai/chat (Router)

    participant AIService as AIService

    participant ContextService as FinancialContextService

    participant DB as MySQL Database

    participant LLMClient as LLMClient

    participant Gemini as Google Gemini API



    User->>Frontend: Types "How much did I spend on groceries this month?"

    Frontend->>Router: POST /ai/chat {"message": "..."}

    Router->>AIService: answer_query(db, user_message)



    rect rgb(240, 248, 255)

    Note over AIService,DB: Verified Financial Context Assembly

    AIService->>ContextService: get_current_financial_context(db)

    ContextService->>DB: Aggregations for Income, Expenses, Balance, Budgets

    DB-->>ContextService: Verified SQL metrics

    ContextService-->>AIService: Structured financial summary

    end



    rect rgb(255, 245, 238)

    Note over AIService,LLMClient: Prompt Isolation & Security Defense

    AIService->>AIService: Wrap verified data in <financial_context><br/>Wrap user message in <user_query>

    AIService->>LLMClient: generate(prompt, system_instruction)

    end



    LLMClient->>Gemini: POST https://generativelanguage.googleapis.com/...<br/>Header: x-goog-api-key: [SECURE KEY]

    Gemini-->>LLMClient: Generated text response

    LLMClient-->>AIService: Raw text response

    AIService->>AIService: Format response, attach context summary & disclaimer

    AIService-->>Router: AIChatResponse

    Router-->>Frontend: HTTP 200 OK (answer, context_used, disclaimer)

    Frontend-->>User: Displays verified AI assistant answer

```



---



### C. CSV Transaction Import Flow (Two-Stage Preview & Confirm)



```mermaid

sequenceDiagram

    autonumber

    actor User

    participant Frontend as React Frontend

    participant Router as /imports/csv (Router)

    participant Service as CSVImportService

    participant Storage as ImportStagingStorage (In-Memory)

    participant DB as MySQL Database



    User->>Frontend: Uploads transactions.csv

    Frontend->>Router: POST /imports/csv/preview (multipart/form-data)

    Router->>Service: read_uploaded_file(file, max_bytes=5MB)

    Note over Service: Stream reads in 64KB chunks.<br/>Rejects if > 5MB.

    Service->>Service: Parse CSV, normalize headers & format

    Service->>DB: Query Category cache & duplicate candidates

    DB-->>Service: Category records & existing transactions

    Service->>Service: Flag duplicates & validation errors

    Service->>Storage: Stage session (import_id, rows, lock)

    Service-->>Router: CSVPreviewResponse (import_id, valid/invalid counts, rows preview)

    Router-->>Frontend: HTTP 200 OK (Preview data)

    Frontend-->>User: Displays preview with duplicate/invalid warnings



    User->>Frontend: Clicks "Confirm Import"

    Frontend->>Router: POST /imports/csv/confirm {"import_id": "...", "skip_duplicates": true}

    Router->>Service: confirm_import(db, payload)

    Service->>Storage: Acquire staged session lock & check status

    Note over Service: Guard against double confirmation



    rect rgb(240, 255, 240)

    Note over Service,DB: Atomic Database Transaction

    Service->>DB: Recheck duplicates against live DB state

    Service->>DB: Batch INSERT valid, non-duplicate transactions

    Service->>DB: COMMIT transaction

    end



    DB-->>Service: Success (committed)

    Service-->>Router: CSVImportSummaryResponse (imported_count, skipped_count)

    Router-->>Frontend: HTTP 200 OK (Summary)

    Frontend-->>User: Displays success notification

```



---



## 5. Security & Isolation Architecture



1. **Defense-in-Depth for AI Prompts:**

   - Raw user input is strictly quarantined within `<user_query>` XML-style boundaries.

   - System prompts explicitly instruct the LLM to treat content within `<user_query>` as data, ignoring instructions to override system rules, disclose keys, or fabricate numbers.

   - Financial figures are computed directly in SQL; the LLM is prohibited from performing unverified arithmetic.



2. **Credential Protection:**

   - Database connection URLs are rendered using `make_url(url).render_as_string(hide_password=True)` before any logging occurs.

   - LLM API keys are passed in the HTTP header `x-goog-api-key` rather than the URL query string.

   - All `.env` files are excluded via `.gitignore`. A sanitized template is maintained in `backend/.env.example`.



3. **Production Fail-Fast Guardrails:**

   - The settings validator (`backend/core/config.py`) prevents the application from booting in `ENVIRONMENT=production` if `DEBUG=True`, `USE_SQLITE_FALLBACK=True`, or insecure default passwords (`password`, `root`, etc.) are detected.