"""Password hashing, sessions and token helpers (stdlib only)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from app import config

PBKDF2_ITERATIONS = 260_000


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def now_iso() -> str:
    return iso(utcnow())


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PBKDF2_ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(24)


def create_session(
    conn: sqlite3.Connection,
    user_id: int,
    user_agent: str | None,
    ip: str | None,
) -> tuple[str, str]:
    token = new_token()
    csrf = new_csrf_token()
    created = utcnow()
    expires = created + timedelta(days=config.SESSION_DAYS)
    with conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, csrf_token, created_at, expires_at, "
            "user_agent, ip) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                token_hash(token),
                user_id,
                csrf,
                iso(created),
                iso(expires),
                (user_agent or "")[:300],
                (ip or "")[:64],
            ),
        )
    return token, csrf


def destroy_session(conn: sqlite3.Connection, token: str) -> None:
    with conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))


def session_from_token(conn: sqlite3.Connection, token: str | None) -> sqlite3.Row | None:
    if not token:
        return None
    return conn.execute(
        "SELECT s.token_hash, s.csrf_token, s.expires_at, u.id AS user_id, u.email, u.name, "
        "u.role, u.title, u.avatar_color, u.is_active, u.company_id, u.is_superadmin, "
        "c.name AS company_name, c.slug AS company_slug, c.is_active AS company_active "
        "FROM sessions s JOIN users u ON u.id = s.user_id "
        "JOIN companies c ON c.id = u.company_id "
        "WHERE s.token_hash = ? AND s.expires_at > ?",
        (token_hash(token), now_iso()),
    ).fetchone()


def cleanup_sessions(conn: sqlite3.Connection) -> int:
    now = now_iso()
    with conn:
        cur = conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute("DELETE FROM email_verifications WHERE expires_at <= ?", (now,))
        conn.execute("DELETE FROM password_resets WHERE expires_at <= ?", (now,))
    return cur.rowcount
