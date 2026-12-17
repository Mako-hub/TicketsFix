"""Runtime configuration for TicketsFix."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("TF_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = Path(os.environ.get("TF_DB", str(DATA_DIR / "tickets.db")))
UPLOAD_DIR = Path(os.environ.get("TF_UPLOAD_DIR", str(DATA_DIR / "uploads")))
STATIC_DIR = BASE_DIR / "static"
SCHEMA_PATH = BASE_DIR / "schema.sql"

APP_NAME = os.environ.get("TF_APP_NAME", "TicketsFix")
APP_TAGLINE = os.environ.get("TF_APP_TAGLINE", "Soporte que no se pierde")
VERSION = "1.0.0"

PUBLIC_URL = os.environ.get("TF_PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")
REGISTRATION_OPEN = os.environ.get("TF_REGISTRATION_OPEN", "1") == "1"
VERIFY_HOURS = int(os.environ.get("TF_VERIFY_HOURS", "24"))

# Empresa creada automáticamente al migrar una instalación de una sola empresa.
DEFAULT_COMPANY_NAME = os.environ.get("TF_DEFAULT_COMPANY_NAME", "MakoTech").strip() or "MakoTech"
SUPPORT_EMAIL = os.environ.get("TF_SUPPORT_EMAIL", "service@makotech.ch").strip()

# SMTP real para verificación de email. Sin host, los correos quedan en el outbox.
SMTP_HOST = os.environ.get("TF_SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("TF_SMTP_PORT", "465"))
SMTP_USER = os.environ.get("TF_SMTP_USER", "").strip()
SMTP_PASSWORD = os.environ.get("TF_SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("TF_SMTP_FROM", "").strip() or SMTP_USER or "no-reply@localhost"
SMTP_TLS = os.environ.get("TF_SMTP_TLS", "ssl").strip().lower()  # ssl | starttls | none

SESSION_COOKIE = "tf_session"
SESSION_DAYS = int(os.environ.get("TF_SESSION_DAYS", "7"))
COOKIE_SECURE = os.environ.get("TF_COOKIE_SECURE", "0") == "1"


def _int_env(name: str, default: int = 0) -> int:
    try:
        return int(os.environ.get(name, str(default)) or default)
    except ValueError:
        return default


# Integración server-to-server con formularios externos (p. ej. makotech.ch).
# Sin TF_INTAKE_API_KEY el endpoint /api/intake/contact queda desactivado (503).
INTAKE_API_KEY = os.environ.get("TF_INTAKE_API_KEY", "").strip()
INTAKE_COMPANY_ID = _int_env("TF_INTAKE_COMPANY_ID", 0)
INTAKE_COMPANY_SLUG = os.environ.get("TF_INTAKE_COMPANY_SLUG", "").strip().lower()
INTAKE_ACTOR_EMAIL = os.environ.get(
    "TF_INTAKE_ACTOR_EMAIL", "web-intake@makotech.invalid"
).strip().lower()
INTAKE_ACTOR_NAME = (
    os.environ.get("TF_INTAKE_ACTOR_NAME", "Formulario web · makotech.ch").strip()
    or "Formulario web"
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_ATTACHMENTS_PER_UPLOAD = 5

ALLOWED_UPLOAD_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
    ".pdf", ".txt", ".log", ".csv", ".json", ".md",
    ".doc", ".docx", ".xls", ".xlsx", ".zip",
}

ALLOWED_UPLOAD_TYPES = {
    "image/png", "image/jpeg", "image/gif", "image/webp", "image/svg+xml",
    "application/pdf", "text/plain", "text/csv", "application/json",
    "text/markdown", "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/zip", "application/octet-stream", "text/x-log",
}
