# Authentication and authorization

## Accounts

`User` stores `id`, normalized lowercase `email`, bcrypt `hashed_password`, `full_name`, `is_active`, and `role` (`user` or `admin`). Registration accepts only email, full name, and password; attempts to submit role or activity flags are rejected.

Passwords require 10 characters and at most 72 UTF-8 bytes, avoiding bcrypt truncation. Each registration creates its categories in the same transaction. Email uniqueness is enforced by the database.

## Sessions and tokens

Each login creates a `UserSession` with SHA-256 hashes of the access and refresh JWTs, an expiration time, and a revoked flag. Raw tokens are returned once to the client and never stored in the database.

Access JWTs last 15 minutes by default; refresh JWTs last 7 days. Configuration is in `ACCESS_TOKEN_MINUTES` and `REFRESH_TOKEN_DAYS`. Tokens require HS256, issuer `kopeyka-ai`, audience `kopeyka-web`, a subject, session ID, token type, unique ID, issued-at time, and expiry. Access tokens and refresh tokens cannot be substituted for each other.

Refresh uses an atomic compare-and-swap of the stored refresh hash. Only one request can rotate a given token. Both tokens rotate; the prior access and refresh tokens stop working. Logout revokes the entire session. Every protected request checks the stored session, current user activity, and current role.

The React client stores the pair in `localStorage["kopeyka.session"]`, attaches the Bearer header, refreshes once on a 401, and retries once. Concurrent requests in the same tab share one refresh operation. Rejected refresh tokens clear the local session; transient network failures allow retry. Signing out calls the backend before clearing local credentials.

## Request examples

Run these examples against a development instance. Example credentials are illustrative, not built-in accounts. In Windows PowerShell use `curl.exe` instead of the `curl` alias.

Register:

```bash
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"alex@example.com","full_name":"Alex Morgan","password":"A-long-example-passphrase"}'
```

Response: 201 with the public profile. The response excludes password hashes.

Login:

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alex@example.com","password":"A-long-example-passphrase"}'
```

Response:

```json
{
  "access_token": "<access JWT>",
  "refresh_token": "<refresh JWT>",
  "token_type": "bearer",
  "expires_in": 900
}
```

Read profile and owned transactions:

```bash
curl http://127.0.0.1:8000/users/me -H "Authorization: Bearer <access JWT>"
curl http://127.0.0.1:8000/transactions -H "Authorization: Bearer <access JWT>"
```

Refresh and store **both** replacement tokens:

```bash
curl -X POST http://127.0.0.1:8000/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<refresh JWT>"}'
```

Logout using a refresh token (works even when access has expired):

```bash
curl -X POST http://127.0.0.1:8000/auth/logout \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<current refresh JWT>"}'
```

Alternatively, POST to logout with a current access Bearer token and no body. Success returns 204.

## Ownership and roles

Every financial entity has a non-null indexed `user_id`. The `get_scoped_db` dependency first authenticates through `Depends(oauth2_scheme)`, rejects inactive users, then binds the account to the SQLAlchemy session.

ORM loader criteria filter row queries, aggregates, joins, and relationship loads. Unscoped sessions see no financial records. Flush validation assigns an owner to new records and prevents ownership changes and cross-owner category references. Business code must use scoped ORM operations; raw SQL and bulk mutations are reserved for explicitly authorized maintenance.

Normal users receive 404 for records outside their workspace, including guessed transaction, category, budget, calendar, and import IDs. CSV previews are bound to both the initiating user and selected workspace. Analytics and AI context use the same scope.

Administrators can list and modify all accounts, edit all financial records, or select one workspace:

```bash
curl http://127.0.0.1:8000/transactions \
  -H "Authorization: Bearer <admin access JWT>" \
  -H "X-Workspace-User: 42"

curl -X PATCH http://127.0.0.1:8000/admin/users/42 \
  -H "Authorization: Bearer <admin access JWT>" \
  -H "Content-Type: application/json" \
  -d '{"is_active":false}'
```

Administrators cannot disable or demote their own account. Role changes and disabling accounts revoke existing sessions. React's route guard improves navigation, but the server is the authorization authority.

## Deployment

Set an unpredictable `JWT_SECRET` of at least 32 characters; use 48 random bytes encoded with `secrets.token_urlsafe(48)`. Production rejects an omitted key, template signing keys, SQLite, fallback mode, and weak database defaults.

Use HTTPS for external deployments. Keep `.env` files out of version control. The nginx image restricts auth request rates and sets a Content Security Policy. CORS is restricted to configured origins; the default app uses a same-origin proxy.

No password reset or email delivery service is included. Create the initial administrator with `python -m backend.manage create-admin`. Never promote the first public registrant automatically.
