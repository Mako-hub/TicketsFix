"""TicketsFix application entry point."""

from __future__ import annotations

import hmac
import logging
import os
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from app import config, security
from app.db import connect, init_db
from app.routers import (
    admin,
    auth,
    clients,
    dashboard,
    equipment,
    intake,
    platform,
    tickets,
)
from app.seed import USERS, seed_demo
from app.services import mailer
from app.services.tickets import get_setting

logging.basicConfig(
    level=getattr(logging, os.environ.get("TF_LOG_LEVEL", "INFO").upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("ticketsfix")

STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_EXEMPT = {
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/resend",
    "/api/auth/forgot",
    "/api/auth/reset",
    # Autenticado por API key compartida (server-to-server), no por cookie/sesión.
    "/api/intake/contact",
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if os.environ.get("TF_SEED", "0") != "0":
        seed_demo()
    conn = connect()
    try:
        security.cleanup_sessions(conn)
    finally:
        conn.close()
    # Correos 'queued' que quedaron a medias por una caída: se reintentan en
    # segundo plano sin bloquear el arranque.
    threading.Thread(target=mailer.recover_stale_queued, daemon=True).start()
    yield


def create_app() -> FastAPI:
    debug = os.environ.get("TF_DEBUG", "0") == "1"
    application = FastAPI(
        title="TicketsFix API",
        version=config.VERSION,
        description="Sistema de tickets con SLA, auditoría y notificaciones.",
        lifespan=lifespan,
        docs_url="/docs" if debug else None,
        redoc_url="/redoc" if debug else None,
        openapi_url="/openapi.json" if debug else None,
    )
    application.add_middleware(GZipMiddleware, minimum_size=900)

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @application.middleware("http")
    async def security_middleware(request: Request, call_next):
        path = request.url.path
        method = request.method

        if method in STATE_CHANGING and path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin and origin != "null":
                if urlsplit(origin).netloc != request.headers.get("host", ""):
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Origen no permitido"},
                    )
            elif origin == "null":
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Origen no permitido"},
                )

            if path not in CSRF_EXEMPT and not path.startswith("/api/auth/join/"):
                token = request.cookies.get(config.SESSION_COOKIE)
                header = request.headers.get("x-csrf-token", "")
                valid = False
                if token and header:
                    conn = connect()
                    try:
                        row = conn.execute(
                            "SELECT csrf_token FROM sessions "
                            "WHERE token_hash = ? AND expires_at > ?",
                            (security.token_hash(token), security.now_iso()),
                        ).fetchone()
                        valid = bool(row) and hmac.compare_digest(row["csrf_token"], header)
                    finally:
                        conn.close()
                if not valid:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Token CSRF inválido o ausente"},
                    )

        response = await call_next(request)

        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; font-src 'self'; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'none'; form-action 'self'",
        )
        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        elif path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    application.include_router(auth.router)
    application.include_router(tickets.router)
    application.include_router(intake.router)
    application.include_router(tickets.attachments_router)
    application.include_router(dashboard.router)
    application.include_router(admin.router)
    application.include_router(clients.router)
    application.include_router(equipment.router)
    application.include_router(platform.router)

    @application.get("/api/public/config", tags=["public"])
    def public_config() -> dict:
        conn = connect()
        try:
            site_name = get_setting(conn, "site_name", config.APP_NAME)
            support_email = get_setting(conn, "support_email", config.SUPPORT_EMAIL)
        finally:
            conn.close()
        demo_mode = os.environ.get("TF_DEMO", "0") != "0"
        demo_accounts = [
            {"role": role, "email": email, "password": password, "name": name}
            for email, name, password, role, _title, _color in USERS
            if role != "requester"
        ]
        if demo_mode:
            demo_accounts.append(
                {"role": "requester", "email": "cliente@ticketsfix.app",
                 "password": "Client123!", "name": "Carla Méndez"}
            )
        return {
            "site_name": site_name,
            "tagline": config.APP_TAGLINE,
            "version": config.VERSION,
            "support_email": support_email,
            "demo_mode": demo_mode,
            "demo_accounts": demo_accounts if demo_mode else [],
            "registration_open": config.REGISTRATION_OPEN,
            "email_verification": True,
        }

    @application.get("/api/public/companies/{slug}", tags=["public"])
    def public_company_info(slug: str) -> dict:
        conn = connect()
        try:
            row = conn.execute(
                "SELECT id, name, slug, is_active FROM companies WHERE slug = ?",
                (slug.strip().lower(),),
            ).fetchone()
            if row is None or not row["is_active"]:
                from fastapi import HTTPException

                raise HTTPException(status_code=404, detail="Empresa no encontrada")
            allow = (
                get_setting(conn, "allow_client_signup", "1", company_id=int(row["id"])) == "1"
            )
            return {
                "name": row["name"],
                "slug": row["slug"],
                "allow_client_signup": allow,
            }
        finally:
            conn.close()

    if config.STATIC_DIR.exists():
        application.mount(
            "/static", StaticFiles(directory=config.STATIC_DIR), name="static"
        )

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(config.STATIC_DIR / "index.html")

    @application.get("/favicon.svg", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(config.STATIC_DIR / "favicon.svg")

    return application


app = create_app()
