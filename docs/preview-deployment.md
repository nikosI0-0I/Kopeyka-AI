# Separate refactor preview on Render

The [deployment shortcut](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2FnikosI0-0I%2FKopeyka-AI%2Ftree%2Frefactor) reads `render.yaml` from **refactor**. It creates a new web service and PostgreSQL database. It does not merge branches, modify main, change the existing landing page, or reuse production data.

## Create the preview

1. Sign in to Render, or create your own account.
2. Open the deployment shortcut above. If asked to select a repository branch, choose **refactor**.
3. Review the Blueprint: `kopeyka-refactor-preview` web service and `kopeyka-refactor-preview-db` database, both on the **Free** plan in Frankfurt. If those resource names already exist, use different names before deployment; never select existing production resources.
4. Create the Blueprint and wait for the database and web deployment to finish.
5. Open the web service's generated HTTPS URL, then register a new test account. Use sample data.
6. Check `/api/ready` and `/api/docs` on that same hostname.

Render generates a signing secret and supplies the private database connection string. No secrets go into Git. Database public access is disabled. HTTPS terminates at Render. The image builds React, runs Alembic, then serves the frontend and authenticated API from the same origin using a single worker.

Automatic deployment is disabled. To publish another tested refactor commit, use **Manual Deploy > Deploy latest commit** on this preview service. Keep the service branch set to `refactor`. Do not add your existing production custom domain.

## Limits and optional features

The [Render free tier](https://render.com/docs/free) sleeps after 15 minutes of inactivity and may take about a minute to wake. Its free PostgreSQL database expires after 30 days. This is a temporary testing environment; choose a paid plan separately if you want longer-term storage. Review Render's usage limits before adding billing details.

Set `LLM_API_KEY` in this web service's Environment settings if you want the AI assistant enabled. Do not paste the key into chat or commit it. Login, finance tracking, imports, and the calendar do not need this key.

Public registration creates normal users. For admin provisioning, use the documented `python -m backend.manage create-admin` command from a trusted environment with database access. Render's free web service does not provide a shell; do not add a public admin-bootstrap endpoint or default password to work around that limit.

CSV previews and login rate counters are in memory. Restarting or sleeping discards unconfirmed imports. Confirmed records are stored in PostgreSQL.

## Local checks of the hosting entry point

From the repository root, after building `frontend/dist`:

```powershell
pip install -r deploy/requirements.txt
python -m uvicorn backend.preview:app --host 127.0.0.1 --port 10000
```

This local command uses SQLite unless you explicitly configure another database. Open `http://127.0.0.1:10000`. The normal two-process local development workflow remains available.

For the complete hosting image:

```bash
docker build -f deploy/preview.Dockerfile -t kopeyka-preview .
```

CI builds this image and has a separate PostgreSQL job that runs migrations, checks schema drift, and tests account isolation and token rotation against a real PostgreSQL service.
