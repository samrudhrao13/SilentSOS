"""Builds the web app: the user screen (/) and the staff area (/staff)."""
import secrets
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from .. import config
from . import auth, staff_routes, user_routes

HERE = Path(__file__).parent

# Shortcuts people naturally type -> the real staff page (the login/role checks still apply there).
ALIASES = {
    "/login": "/staff/login", "/admin": "/staff", "/staff/home": "/staff", "/staff/logout": "/staff",
    "/dashboard": "/staff/dashboard", "/alerts": "/staff/dashboard", "/staff/alerts": "/staff/dashboard",
    "/enrol": "/staff/enrol", "/enroll": "/staff/enrol", "/staff/enroll": "/staff/enrol",
    "/users": "/staff/users", "/practice": "/staff/practice",
    "/trials": "/staff/trials", "/test": "/staff/trials", "/staff/test": "/staff/trials",
    "/metrics": "/staff/trials", "/staff/metrics": "/staff/trials",
}


def create_app(engine, db, secret_key: str | None = None) -> FastAPI:
    app = FastAPI(title="SilentSOS", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key or secrets.token_urlsafe(32),  # new key each start = staff log in again
        session_cookie="silentsos_staff",
        max_age=config.SESSION_HOURS * 3600,
        same_site="strict",
        https_only=False,  # local demo over http://127.0.0.1
    )
    app.state.engine = engine
    app.state.db = db
    app.state.login_guard = auth.LoginGuard()
    app.state.templates = Jinja2Templates(directory=str(HERE / "templates"))
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")

    @app.exception_handler(auth.NotLoggedIn)
    async def _not_logged_in(request: Request, exc):
        if request.url.path.startswith(("/staff/api", "/staff/video")):
            return JSONResponse({"error": "login required"}, status_code=401)
        return RedirectResponse("/staff/login", status_code=303)

    @app.exception_handler(auth.Forbidden)
    async def _forbidden(request: Request, exc):
        return JSONResponse({"error": "admin only"}, status_code=403)

    for src, dst in ALIASES.items():      # GET only: logging out is a POST button, so /staff/logout just goes home
        app.add_api_route(src, (lambda d: (lambda: RedirectResponse(d, status_code=303)))(dst),
                          methods=["GET"], include_in_schema=False)

    @app.get("/favicon.ico", include_in_schema=False)
    async def _favicon():
        return Response(status_code=204)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        path = request.url.path
        if exc.status_code == 404 and not path.startswith(("/api", "/staff/api", "/static")):
            return app.state.templates.TemplateResponse(request, "not_found.html", {"path": path}, status_code=404)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    app.include_router(user_routes.router)
    app.include_router(staff_routes.router)
    return app
