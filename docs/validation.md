# Refactor validation

Validated locally on Windows on 2026-11-30.

| Check | Result |
| --- | --- |
| Backend `python -m pytest -q` | 121 passed, 4 skipped |
| Backend `python -m flake8 backend` | Passed configured correctness checks |
| Alembic upgrade and `alembic check` | Passed on SQLite; no schema drift |
| Legacy-data migration regression | Existing records preserved in disabled legacy workspace |
| Clean frontend `npm ci` | Passed |
| Jest / React Testing Library | 13 tests passed |
| ESLint | Passed |
| Vite production build | Passed |
| `git diff --check` | Passed |
| `npm audit --omit=dev` | No reported vulnerabilities |

Browser checks covered registration, login, a private dashboard, transaction creation, calendar creation and paid status, logout, the admin directory, and opening another user's workspace. Desktop and mobile layouts were inspected; the mobile dashboard chart fits without horizontal overflow.

Backend tests cover token validation, rotation and revocation; inactive accounts; admin/user boundaries; cross-user record and aggregate isolation; CSV staging ownership and limits; calendar CRUD; and AI context isolation with a mocked provider. Frontend tests cover form validation, private/admin routes, refresh and retry, concurrent refresh requests, and refresh failures.

## Checks requiring another environment

- Docker is not installed locally. GitHub Actions for commit a848970 passed both original image builds and the live MySQL job; the full Compose stack has not been launched locally.
- Local live MySQL/PostgreSQL tests and two live AI tests were skipped. No external AI credentials were supplied.
- The preview deployment adds a combined hosting image and a PostgreSQL integration job. Hosting route tests and Render Blueprint schema validation passed locally; deployment still requires a Render account.
- Pytest reports six upstream FastAPI/Starlette deprecation warnings, with no failures.
- The complete npm audit reports 18 moderate findings through development-only Jest dependencies (`glob` / `minimatch`). No runtime dependencies are affected in the current audit. npm's proposed complete fix changes the Jest major version; it was not applied automatically. Review these tooling updates before using untrusted test projects or glob patterns.

This record describes verified behavior, not a production deployment or a complete security audit.

## Live preview AI verification

On 2026-11-30, the preview was redeployed with its Gemini key stored only in Render. The previous model returned HTTP 404 for this account. After selecting `gemini-3.5-flash-lite`, AI chat correctly reported the sample account's total recorded spending of EUR 12.50. No real user financial data was used in the test.
