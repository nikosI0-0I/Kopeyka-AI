"""Single-origin preview host: existing API under /api and built React pages."""
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
import os
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from backend.main import app as api_app

FRONTEND_ROUTES = {
    "/", "/login", "/register", "/dashboard", "/transactions",
    "/calendar", "/budgets", "/assistant", "/admin",
}
AUTH_PATHS = {"/api/auth/login", "/api/auth/register", "/api/auth/token", "/api/auth/refresh"}
CSP = (
    "default-src 'self'; script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


def create_preview_app(directory: Path) -> FastAPI:
    directory = Path(directory).resolve()

    @asynccontextmanager
    async def lifespan(application):
        if not (directory / "index.html").is_file():
            raise RuntimeError("Build the React frontend before starting the preview host.")
        async with api_app.router.lifespan_context(api_app):
            yield

    application = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    # One process is intentional: CSV previews and these short-lived limits are in memory.
    attempts = OrderedDict()

    @application.middleware("http")
    async def preview_headers_and_limits(request: Request, call_next):
        now = monotonic()
        if request.method == "POST" and request.url.path.rstrip("/") in AUTH_PATHS:
            while attempts and now - next(iter(attempts.values()))[0] >= 60:
                attempts.popitem(last=False)
            address = request.client.host if request.client else "unknown"
            started, count = attempts.get(address, (now, 0))
            if count >= 30:
                return JSONResponse(
                    {"detail": "Too many authentication requests. Try again shortly."},
                    status_code=429,
                    headers={"Retry-After": str(max(1, int(60 - (now - started))))},
                )
            if address not in attempts and len(attempts) >= 4096:
                attempts.popitem(last=False)
            attempts[address] = (started, count + 1)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["X-Frame-Options"] = "DENY"
        if not request.url.path.startswith("/api/"):
            response.headers["Content-Security-Policy"] = CSP
        if request.url.path.startswith("/assets/") and response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-store"
        return response

    application.mount("/api", api_app)
    application.mount("/assets", StaticFiles(directory=directory / "assets", check_dir=False))

    @application.get("/robots.txt", include_in_schema=False)
    async def robots():
        return PlainTextResponse("User-agent: *\nDisallow: /\n")

    @application.get("/favicon.svg", include_in_schema=False)
    async def favicon():
        if not (directory / "favicon.svg").is_file():
            return JSONResponse({"detail": "Not found"}, status_code=404)
        return FileResponse(directory / "favicon.svg", media_type="image/svg+xml")

    @application.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        if "/" + path.rstrip("/") not in FRONTEND_ROUTES:
            return JSONResponse({"detail": "Not found"}, status_code=404)
        return FileResponse(directory / "index.html", media_type="text/html")

    return application


app = create_preview_app(Path(os.environ.get("FRONTEND_DIST", "frontend/dist")))
