# Contributing to Kopeyka AI

Thank you for contributing to Kopeyka AI. This project is developed collaboratively for the Riga Technical University course *Adaptive Data Processing Systems (English)*.

To maintain code quality, architecture consistency, and prevent regressions, all team members are expected to adhere to the guidelines set out below.

---

## 1. Git Branching Strategy

We follow a feature-branch workflow. Direct pushes to `main` are restricted.

### Branch Naming Conventions
Always create descriptive branch names prefixed with the type of work:

| Branch Prefix | Purpose | Example |
| :--- | :--- | :--- |
| `feature/` | New user-facing or system capabilities | `feature/auth-jwt-implementation` |
| `bugfix/` | Fixes for identified defects or edge cases | `bugfix/fix-csv-date-parsing` |
| `refactor/` | Code restructuring without altering behavior | `refactor/modularize-services` |
| `docs/` | Documentation additions or updates | `docs/update-api-reference` |
| `test/` | Adding or updating automated tests | `test/add-budget-edge-cases` |

### Workflow Steps
1. Ensure your local `main` branch is up to date:
   ```bash
   git checkout main
   git pull origin main
   ```
2. Create and switch to your feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Commit your changes incrementally with clear messages.
4. Keep your branch synced with `main` using rebase:
   ```bash
   git fetch origin
   git rebase origin/main
   ```

---

## 2. Commit Message Conventions

We adhere to the [Conventional Commits](https://www.conventionalcommits.org/) standard. Each commit message must follow this format:

```
<type>(<scope>): <short imperative summary>

[optional detailed body]
```

### Types
- `feat`: A new feature or endpoint.
- `fix`: A bug fix or error correction.
- `docs`: Documentation updates only.
- `style`: Formatting, missing semi-colons, whitespace (no code change).
- `refactor`: Refactoring code without adding features or fixing bugs.
- `test`: Adding new tests or refactoring existing tests.
- `chore`: Maintenance tasks, dependency updates, tooling configuration.

### Examples
- `feat(csv): add streaming size validation to upload handler`
- `fix(budget): prevent negative monthly limits in service layer`
- `docs(api): document /analytics/comparison endpoint`
- `test(ai): add prompt injection defense regression test`

---

## 3. Pull Request (PR) Workflow

1. **Self-Review:**
   - Run tests locally before pushing: `pytest -v`.
   - Verify that no untracked secrets, credentials, or `.env` files are included: `git status`.
2. **Push to Remote:**
   ```bash
   git push origin feature/your-feature-name
   ```
3. **Open Pull Request:**
   - Target branch: `main`.
   - Include a concise title matching your commit format.
   - Fill out the PR description template:
     ```markdown
     ### Summary
     Brief explanation of what this PR introduces or fixes.

     ### Changes Made
     - List of specific modifications

     ### Testing Performed
     - Mention which tests were executed (e.g. `pytest -m "not mysql"`, `pytest -v`)
     - Number of tests passing

     ### Security Checklist
     - [ ] No hardcoded passwords, API keys, or credentials
     - [ ] Input data is validated with Pydantic schemas
     - [ ] No raw SQL string interpolation
     ```
4. **Peer Review:**
   - Every PR requires at least one peer approval before merging.
   - Address review comments with additional commits or discussions.
5. **Merge:**
   - Squash and merge (or rebase merge) to preserve a clean, linear git history on `main`.

---

## 4. Testing Requirements

- **Never Weaken or Delete Existing Tests:** Existing tests guard previously verified phases. Any modification of an existing test assertion requires justification in the PR.
- **Write Regression Tests for Every Bug Fix:** If fixing a defect, write a failing test first, verify that it reproduces the bug, and then show that your fix makes it pass.
- **Maintain Separation Between SQLite and MySQL:**
  - Fast unit and API tests must run against SQLite (`StaticPool`).
  - Tests requiring a live MySQL instance must be decorated with `@pytest.mark.mysql`.
- **Target Zero Failures:** All 85+ tests must pass before code is merged:
  ```bash
  pytest -v
  ```

---

## 5. Code Quality & Architectural Rules

### Backend Guidelines
1. **Layered Separation of Concerns:**
   - **Routers (`backend/routers/`):** Keep endpoints lean. Validate inputs with Pydantic schemas, invoke domain services, handle HTTP status codes, and return schemas. Do NOT place raw business logic or multi-step database queries in routers.
   - **Services (`backend/services/`):** Encapsulate all business logic, aggregations, validations, and database transactions here.
   - **Models (`backend/models/`):** Pure SQLAlchemy ORM models with database constraints and relationship definitions.
   - **Schemas (`backend/schemas/`):** Pydantic models for strict data validation, conversion, and response serialization.
2. **Database Transactions:**
   - Never commit blindly in dependency fixtures. Commits must be deliberate within services or endpoint transaction blocks.
   - Always wrap multi-statement writes in `try ... except` blocks with explicit `db.rollback()` on exceptions.
3. **Security First:**
   - **Never Log Secrets:** Use `mask_db_url()` for database logs. Never log API keys, bearer tokens, or plaintext credentials.
   - **Prompt Injection Defense:** Treat user input to LLMs as untrusted data. Wrap user queries in `<user_query>` tags and keep database context segregated within `<financial_context>`.
   - **Financial Precision:** Always use `Decimal` / `Numeric(12, 2)` for monetary calculations. Never use floating point numbers for financial balances.

### Frontend Guidelines
1. **Maintain Visual Design:** Preserve existing styling, color scheme, and component hierarchies in `frontend/src/`.
2. **API Communication:** Use environment variables (`VITE_API_URL`) rather than hardcoding `http://localhost:8000`.
3. **Linting:** Run `npm run lint` (using ESLint) to verify frontend code quality.

---

## 6. Getting Help

If you encounter issues with database migrations, Docker, or external LLM credentials, consult the documentation in `docs/`:
- [Architecture Overview](docs/architecture.md)
- [Database Schema & Migrations](docs/database.md)
- [REST API Reference](docs/api-documentation.md)
- [Team Roles & Ownership Map](docs/team-roles.md)
