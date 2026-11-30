# KopeykaAIMulti-User

Kopeyka AI is a personal finance application developed for Riga Technical University's **Adaptive Data Processing Systems (English), 2026/27** course. This refactor extends the existing FastAPI and React application with private accounts, role-based access, an expense planner, and a fully connected English interface.

## Features

- Register, sign in, rotate JWT access/refresh tokens, and sign out with server-side session revocation.
- Separate transactions, categories, monthly budgets, analytics, CSV imports, and AI context for every account.
- Eleven starter categories created atomically with each registration.
- Administrators can manage users and open any user's workspace. Public registration always creates a normal user.
- Transaction creation, editing, deletion, filtering, pagination, and CSV preview/confirmation.
- Monthly calendar with planned amounts, notes, and paid/unpaid status. Plans do not automatically post transactions.
- Dashboard, budget progress, and the existing database-grounded AI assistant.
- Burgundy/blush responsive UI, labelled controls, keyboard-accessible dialogs, and reduced-motion support.

## Stack

Python 3.12+, FastAPI, SQLAlchemy, Alembic, bcrypt, PyJWT; SQLite locally and MySQL 8.4 with Docker. React 19, React Router, Vite, Jest, React Testing Library, ESLint. Money is stored as `Numeric(12, 2)`; API amounts are decimal strings.

## Run locally without Docker

Run backend commands **from the repository root**, not from `backend/`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
python -m alembic upgrade head
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

On macOS/Linux, activate with `source .venv/bin/activate` and copy with `cp`. SQLite is selected by default; no database server is required. Generate a persistent signing key with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and set `JWT_SECRET` in `backend/.env`. Without it, development generates an ephemeral key and sessions expire when the server restarts.

In a second terminal (Node.js 24 recommended):

```bash
cd frontend
npm ci
npm run dev
```

Open **http://127.0.0.1:5173** and create an account. Vite proxies `/api` to the backend; `frontend/.env.example` documents the optional API override.

Create an administrator explicitly from the repository root:

```bash
python -m backend.manage create-admin
```

The command prompts for name, email, and password without echoing the password. There are no default admin credentials. Sign in with that account to see **Admin Panel**. It supports changing names/roles, disabling or reactivating users, and opening their financial workspaces. A current administrator cannot disable or demote themselves.

## Separate online preview

Use the [Render preview setup](docs/preview-deployment.md) to deploy **refactor** to a new service with its own PostgreSQL database. The existing site and main branch stay separate. Free hosting is intended for temporary testing.

## Run with Docker Compose

1. Copy `.env.example` to `.env` in the repository root.
2. Replace `DB_PASSWORD`, `DB_ROOT_PASSWORD`, and `JWT_SECRET` with distinct generated secrets. Placeholder signing keys are rejected in production.
3. Start the application:

```bash
docker compose up --build -d
docker compose exec backend python -m backend.manage create-admin
```

- App: **http://localhost:8080**
- Swagger: **http://localhost:8000/docs**
- Readiness: **http://localhost:8000/ready**

Compose runs MySQL, FastAPI, and nginx/React. MySQL data persists in a named volume. Backend migrations run before startup, and health checks order service startup. Both published ports bind only to localhost. Use an HTTPS reverse proxy and set the exact CORS origin before exposing a deployment externally. nginx applies an authentication request rate limit and security headers. The CI workflow builds images; it does **not** publish images or deploy automatically.

`docker compose down` stops the services without deleting the database volume.

## Existing databases and migrations

Back up your database before upgrading. The new Alembic revision follows the existing initial revision, adding `users`, `user_sessions`, `calendar_events`, and non-null `user_id` columns on financial tables. Category names are unique per user.

Historical records are preserved under an **inactive Legacy workspace** with an unusable password. They are never assigned to the first registrant. An administrator can view and manage these records by opening that workspace. Ownership cannot be changed through ordinary CRUD requests.

For an existing database previously created using `create_all` rather than Alembic, verify that its schema matches the original initial revision, back it up, then run:

```bash
python -m alembic stamp 242d8672b9ad
python -m alembic upgrade head
```

Do not stamp an unknown or partially migrated schema. Downgrade is allowed for an empty or legacy-only database; it refuses to discard populated multi-user accounts or calendar plans. Restore the pre-migration backup for a full rollback.

## API and authentication

Interactive OpenAPI documentation: **http://127.0.0.1:8000/docs**. Use the Swagger **Authorize** button with your email as the username.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | Create a user and starter categories |
| POST | `/auth/login` | Return access and refresh JWTs |
| POST | `/auth/refresh` | Rotate both tokens atomically |
| POST | `/auth/logout` | Revoke the session |
| GET | `/users/me` | Current active user's profile |
| GET / PATCH | `/admin/users`, `/admin/users/{id}` | Administrator account management |
| GET / POST | `/transactions`, `/categories`, `/budgets`, `/calendar` | List/create owned records |
| GET / PUT / DELETE | `/{resource}/{id}` | Read/update/delete an owned record |
| POST | `/imports/csv/preview`, `/imports/csv/confirm` | Preview and confirm CSV import |
| POST | `/transactions/import` | Direct CSV import |
| GET | `/analytics/*` | Scoped financial summaries |
| POST | `/ai/chat` | AI response using the current workspace |

All business routes require `Authorization: Bearer <access_token>`. The root, health/readiness, authentication, and OpenAPI routes are public. See [Authentication and request examples](docs/authentication.md).

Administrators using the API directly can access all financial records. To operate within one workspace, send `X-Workspace-User: <user_id>`. The UI always selects a specific workspace. Ordinary users cannot select another account. Cross-user record lookups return 404.

## CSV example

```csv
date,amount,description,category,type
2026-11-30,48.50,Weekly groceries,Food & Groceries,expense
2026-11-30,2000.00,Monthly salary,Salary,income
```

The existing parser supports alternate headers, European decimal formats, and duplicate checks. The UI previews counts and row errors, then imports valid rows while skipping duplicates and invalid rows. Import previews belong to their creator and selected workspace.

## AI configuration

The inherited client currently uses **Google Gemini**. Set `LLM_API_KEY` and an available `LLM_MODEL` in `backend/.env` or Compose's root `.env`. The example selects `gemini-3.5-flash-lite`; model availability depends on your provider account. The default uses [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite), verified with the deployed preview's account. No external key is bundled. Without a key the assistant returns a clear service-unavailable message; finance features continue working.

The selected workspace's financial summaries are sent to the configured AI provider when a user asks a question. The client renders responses as plain text. Mocked tests verify that another user's amounts do not enter that context.

## Tests and CI

```bash
python -m pytest -q
python -m flake8 backend
cd frontend
npm test
npm run lint
npm run build
```

The default test suite isolates SQLite databases and skips live MySQL/LLM tests when their settings are absent. The original regression assertions are retained; their fixtures now create an owner and authenticate API requests. New tests use actual tokens and independent accounts.

To run live MySQL tests, point `TEST_DATABASE_URL` at a **dedicated disposable test database**, migrate it with `DATABASE_URL` set to that same URL, then run `python -m pytest -m mysql`. Never use a production database for tests.

GitHub Actions runs Python tests/flake8, `npm ci`, Jest, ESLint, the frontend build, Docker image builds, and a separate MySQL integration job. Push triggers target `refactor` and `codex/**`; pull requests are also checked. No push/deploy credentials are needed.

## Operational boundaries

- CSV previews use the inherited in-memory staging store with a one-hour TTL. Run one backend worker, as Compose does. Restarting loses unconfirmed previews. Move staging to shared database/Redis storage before adding replicas.
- JWTs are stored in browser localStorage as requested. This requires strong XSS prevention; the production nginx configuration includes a CSP. A future HttpOnly-cookie design would reduce token exposure to browser scripts.
- Disabling an account or changing its role revokes all its sessions. Records are preserved; user management deliberately avoids destructive account deletion.
- Email syntax is validated, but email verification, password reset, MFA, and recurring calendar rules are outside this implementation.
- All documentation and UI in this refactor are in English. The separate `website/` landing-page directory is preserved.

See [validation results and environment limits](docs/validation.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for team practices.
