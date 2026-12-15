"""Authentication endpoints."""

from __future__ import annotations

import threading
import time
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from app import config, i18n, security
from app.deps import CurrentUser, Db, client_ip, public_company, public_user
from app.models import (
    ForgotPasswordIn,
    JoinCompanyIn,
    LoginIn,
    PasswordChangeIn,
    ProfileUpdateIn,
    RegisterIn,
    ResendIn,
    ResetPasswordIn,
)
from app.services import mailer, tenants
from app.services.tickets import get_setting

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Hash ficticio para igualar tiempos de PBKDF2 cuando el email no existe.
_DUMMY_HASH = security.hash_password("ticketsfix-dummy-timing-guard")

# Simple in-process brute-force protection. Good enough for a single node.
_ATTEMPTS: dict[str, list[float]] = {}
_ATTEMPT_LOCK = threading.Lock()
_LAST_CLEANUP: float = 0.0
WINDOW_SECONDS = 10 * 60
MAX_ATTEMPTS = 8


def _maybe_cleanup(conn) -> None:
    global _LAST_CLEANUP
    now = time.time()
    if now - _LAST_CLEANUP < 3600:
        return
    _LAST_CLEANUP = now
    cutoff = now - WINDOW_SECONDS
    with _ATTEMPT_LOCK:
        stale = [k for k, ts in _ATTEMPTS.items() if not any(t > cutoff for t in ts)]
        for k in stale:
            _ATTEMPTS.pop(k, None)
    try:
        security.cleanup_sessions(conn)
    except Exception:  # noqa: BLE001 - best-effort housekeeping
        pass


def _is_blocked(key: str, limit: int = MAX_ATTEMPTS) -> bool:
    cutoff = time.time() - WINDOW_SECONDS
    with _ATTEMPT_LOCK:
        recent = [t for t in _ATTEMPTS.get(key, []) if t > cutoff]
        _ATTEMPTS[key] = recent
        return len(recent) >= limit


def _record_failure(key: str) -> None:
    with _ATTEMPT_LOCK:
        _ATTEMPTS.setdefault(key, []).append(time.time())


# Separate, higher bucket for outbound email (register/join/resend/forgot):
# blocks SMTP floods without breaking legitimate flows (or the test suite).
MAX_SENDS = 30


def _record_send(key: str) -> None:
    _record_failure(f"send|{key}")


def _send_blocked(key: str) -> bool:
    return _is_blocked(f"send|{key}", MAX_SENDS)


def _clear_failures(key: str) -> None:
    with _ATTEMPT_LOCK:
        _ATTEMPTS.pop(key, None)


def _issue_verification(
    conn,
    user_id: int,
    email: str,
    name: str,
    *,
    company_id: int | None = None,
    company_name: str | None = None,
    lang: str = "es",
    background: BackgroundTasks | None = None,
) -> str:
    token = security.new_token()
    expires = security.utcnow() + timedelta(hours=config.VERIFY_HOURS)
    with conn:
        conn.execute("DELETE FROM email_verifications WHERE user_id = ?", (user_id,))
        conn.execute(
            "INSERT INTO email_verifications (token_hash, user_id, email, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (security.token_hash(token), user_id, email, security.now_iso(), security.iso(expires)),
        )
    mailer.send_verification(
        email,
        name,
        token,
        company_id=company_id,
        company_name=company_name,
        lang=lang,
        background=background,
    )
    return token


_VERIFY_PAGE = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · TicketsFix</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin:0; min-height:100vh; display:grid; place-items:center;
         font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
         background:#07090e; color:#f8fafc; }}
  .card {{ background:#0f172a; border:1px solid #1e293b; border-radius:18px;
          padding:36px 34px; max-width:420px; text-align:center;
          box-shadow:0 24px 60px rgba(0,0,0,.55); }}
  .mark {{ width:46px; height:46px; border-radius:13px; margin:0 auto 18px;
          display:grid; place-items:center; font-size:22px; color:#07090e;
          background:linear-gradient(135deg,#f59e0b,#ea580c); }}
  h1 {{ font-size:19px; margin:0 0 10px; }}
  p {{ font-size:14px; line-height:1.55; color:#94a3b8; margin:0 0 22px; }}
  a.btn {{ display:inline-block; background:linear-gradient(135deg,#f59e0b,#ea580c);
       color:#07090e; text-decoration:none; padding:11px 22px; border-radius:10px;
       font-size:14px; font-weight:700; }}
  .credit {{ margin-top:22px; font-size:11.5px; color:#64748b; }}
  .credit a {{ color:#94a3b8; text-decoration:none; }}
</style></head>
<body><main class="card">
  <div class="mark">{emoji}</div>
  <h1>{title}</h1>
  <p>{message}</p>
  <a class="btn" href="/">{action}</a>
  <div class="credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener">makotech.ch</a></div>
</main></body></html>"""


def _verify_page(
    title: str, message: str, emoji: str, action: str, lang: str = "es"
) -> HTMLResponse:
    return HTMLResponse(
        _VERIFY_PAGE.format(
            lang=lang, title=title, message=message, emoji=emoji, action=action
        )
    )


@router.post("/register", status_code=201)
def register(
    payload: RegisterIn, request: Request, background: BackgroundTasks, db: Db
) -> dict:
    lang = i18n.request_lang(request)
    if not config.REGISTRATION_OPEN:
        raise HTTPException(status_code=403, detail=i18n.tr(lang, "err_reg_closed"))

    key = f"register|{client_ip(request)}"
    if _is_blocked(key) or _send_blocked(key):
        raise HTTPException(
            status_code=429,
            detail=i18n.tr(lang, "err_rate_limit"),
        )

    row = db.execute(
        "SELECT u.*, c.name AS company_name, c.slug AS company_slug "
        "FROM users u JOIN companies c ON c.id = u.company_id WHERE u.email = ?",
        (payload.email,),
    ).fetchone()
    if row is not None:
        if row["email_verified"]:
            _record_failure(key)
            raise HTTPException(
                status_code=409,
                detail=i18n.tr(lang, "err_email_exists"),
            )
        _issue_verification(
            db,
            row["id"],
            row["email"],
            row["name"],
            company_id=row["company_id"],
            company_name=row["company_name"],
            lang=lang,
            background=background,
        )
        _record_send(key)  # cuenta los envíos: evita bombardeo ilimitado de correo
        return {
            "ok": True,
            "mail_sent": mailer.smtp_configured(),
        }

    with db:
        company = tenants.create_company(db, payload.company_name)
        company_id = int(company["id"])
        tenants.seed_defaults(
            db, company_id, company["name"], support_email=payload.email, lang=lang
        )
        cur = db.execute(
            "INSERT INTO users (company_id, email, name, password_hash, role, title, "
            "avatar_color, is_active, is_superadmin, email_verified, created_at) "
            "VALUES (?, ?, ?, ?, 'admin', ?, ?, 1, 0, 0, ?)",
            (
                company_id,
                payload.email,
                payload.name,
                security.hash_password(payload.password),
                i18n.ROLE_LABELS.get(lang, i18n.ROLE_LABELS["es"])["admin"],
                "#6366f1",
                security.now_iso(),
            ),
        )
    _issue_verification(
        db,
        int(cur.lastrowid),
        payload.email,
        payload.name,
        company_id=company_id,
        company_name=company["name"],
        lang=lang,
        background=background,
    )
    _record_send(key)  # cuenta el envío: limita altas/correos por IP
    return {
        "ok": True,
        "mail_sent": mailer.smtp_configured(),
        "company": tenants.company_json(company),
    }


@router.post("/join/{slug}", status_code=201)
def join_company(
    slug: str,
    payload: JoinCompanyIn,
    request: Request,
    background: BackgroundTasks,
    db: Db,
) -> dict:
    lang = i18n.request_lang(request)
    key = f"join|{client_ip(request)}"
    if _is_blocked(key) or _send_blocked(key):
        raise HTTPException(status_code=429, detail=i18n.tr(lang, "err_rate_limit"))

    company = db.execute(
        "SELECT id, name, slug, is_active FROM companies WHERE slug = ?",
        (slug.strip().lower(),),
    ).fetchone()
    if company is None or not company["is_active"]:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")

    company_id = int(company["id"])
    if get_setting(db, "allow_client_signup", "1", company_id=company_id) != "1":
        raise HTTPException(status_code=403, detail=i18n.tr(lang, "err_join_closed"))

    existing = db.execute(
        "SELECT u.*, c.name AS company_name FROM users u "
        "JOIN companies c ON c.id = u.company_id WHERE u.email = ?",
        (payload.email,),
    ).fetchone()
    if existing is not None:
        if existing["email_verified"] or existing["company_id"] != company_id:
            _record_failure(key)
            raise HTTPException(status_code=409, detail=i18n.tr(lang, "err_email_exists"))
        _issue_verification(
            db,
            existing["id"],
            existing["email"],
            existing["name"],
            company_id=company_id,
            company_name=company["name"],
            lang=lang,
            background=background,
        )
        _record_send(key)  # cuenta el reenvío: evita spam de verificación
        return {
            "ok": True,
            "mail_sent": mailer.smtp_configured(),
            "company": tenants.company_json(company),
        }

    with db:
        cur = db.execute(
            "INSERT INTO users (company_id, email, name, password_hash, role, title, "
            "avatar_color, is_active, is_superadmin, email_verified, created_at) "
            "VALUES (?, ?, ?, ?, 'requester', NULL, '#f97316', 1, 0, 0, ?)",
            (
                company_id,
                payload.email,
                payload.name,
                security.hash_password(payload.password),
                security.now_iso(),
            ),
        )
    _issue_verification(
        db,
        int(cur.lastrowid),
        payload.email,
        payload.name,
        company_id=company_id,
        company_name=company["name"],
        lang=lang,
        background=background,
    )
    _record_send(key)  # cuenta el envío: limita altas por IP
    return {
        "ok": True,
        "mail_sent": mailer.smtp_configured(),
        "company": tenants.company_json(company),
    }


@router.post("/resend")
def resend_verification(
    payload: ResendIn, request: Request, background: BackgroundTasks, db: Db
) -> dict:
    lang = i18n.request_lang(request)
    key = f"resend|{client_ip(request)}"
    if _is_blocked(key) or _send_blocked(key):
        raise HTTPException(
            status_code=429,
            detail=i18n.tr(lang, "err_rate_limit"),
        )
    row = db.execute(
        "SELECT u.*, c.name AS company_name "
        "FROM users u JOIN companies c ON c.id = u.company_id WHERE u.email = ?",
        (payload.email,),
    ).fetchone()
    if row is not None and not row["email_verified"]:
        _issue_verification(
            db,
            row["id"],
            row["email"],
            row["name"],
            company_id=row["company_id"],
            company_name=row["company_name"],
            lang=lang,
            background=background,
        )
        _record_send(key)  # cuenta el reenvío: evita spam de verificación
    else:
        _record_failure(key)
    return {"ok": True, "mail_sent": mailer.smtp_configured()}


@router.get("/verify")
def verify_email(
    token: str, request: Request, db: Db, lang: str | None = None
) -> HTMLResponse:
    code = i18n.pick_lang(request.headers.get("accept-language"), explicit=lang)
    row = db.execute(
        "SELECT * FROM email_verifications WHERE token_hash = ?",
        (security.token_hash(token),),
    ).fetchone()

    if row is None or row["used_at"]:
        return _verify_page(
            i18n.tr(code, "verify_invalid_title"),
            i18n.tr(code, "verify_invalid_msg"),
            "⚠️",
            i18n.tr(code, "verify_back"),
            lang=code,
        )

    expires = security.parse_iso(row["expires_at"])
    if expires is not None and expires < security.utcnow():
        return _verify_page(
            i18n.tr(code, "verify_expired_title"),
            i18n.tr(code, "verify_expired_msg"),
            "⏳",
            i18n.tr(code, "verify_back"),
            lang=code,
        )

    with db:
        db.execute(
            "UPDATE users SET email_verified = 1 WHERE id = ?",
            (row["user_id"],),
        )
        db.execute(
            "UPDATE email_verifications SET used_at = ? WHERE token_hash = ?",
            (security.now_iso(), row["token_hash"]),
        )
        db.execute(
            "DELETE FROM email_verifications WHERE user_id = ? AND token_hash != ?",
            (row["user_id"], row["token_hash"]),
        )

    return _verify_page(
        i18n.tr(code, "verify_ok_title"),
        i18n.tr(code, "verify_ok_msg"),
        "✅",
        i18n.tr(code, "verify_enter"),
        lang=code,
    )


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE,
        value=token,
        max_age=config.SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        path="/",
    )


@router.post("/login")
def login(payload: LoginIn, request: Request, response: Response, db: Db) -> dict:
    lang = i18n.request_lang(request)
    key = f"{client_ip(request)}|{payload.email}"
    if _is_blocked(key):
        raise HTTPException(
            status_code=429,
            detail=i18n.tr(lang, "err_rate_limit"),
        )

    row = db.execute(
        "SELECT u.*, c.name AS company_name, c.slug AS company_slug, "
        "c.is_active AS company_active "
        "FROM users u JOIN companies c ON c.id = u.company_id WHERE u.email = ?",
        (payload.email,),
    ).fetchone()
    pw_hash = row["password_hash"] if row is not None else _DUMMY_HASH
    pw_ok = security.verify_password(payload.password, pw_hash)
    if row is None or not row["is_active"] or not pw_ok:
        _record_failure(key)
        raise HTTPException(status_code=401, detail=i18n.tr(lang, "err_bad_creds"))

    _clear_failures(key)

    if not row["email_verified"]:
        raise HTTPException(
            status_code=403,
            detail=i18n.tr(lang, "err_unverified"),
        )

    if not row["company_active"] and not row["is_superadmin"]:
        raise HTTPException(
            status_code=403,
            detail=i18n.tr(lang, "err_company_suspended"),
        )

    token, csrf = security.create_session(
        db,
        row["id"],
        request.headers.get("user-agent"),
        client_ip(request),
    )
    _maybe_cleanup(db)
    with db:
        db.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (security.now_iso(), row["id"]),
        )
    _set_session_cookie(response, token)
    user = dict(row)
    return {
        "user": public_user(user),
        "company": public_company(user),
        "csrf_token": csrf,
    }


@router.post("/logout")
def logout(request: Request, response: Response, db: Db) -> dict:
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        security.destroy_session(db, token)
    response.delete_cookie(config.SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser) -> dict:
    return {
        "user": public_user(user),
        "company": public_company(user),
        "csrf_token": user["csrf_token"],
    }


@router.patch("/profile")
def update_profile(payload: ProfileUpdateIn, user: CurrentUser, db: Db) -> dict:
    with db:
        db.execute(
            "UPDATE users SET name = ?, title = ? WHERE id = ?",
            (payload.name.strip(), (payload.title or "").strip() or None, user["id"]),
        )
    row = db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    return {"user": public_user(dict(row))}


@router.post("/password")
def change_password(payload: PasswordChangeIn, request: Request, user: CurrentUser, db: Db) -> dict:
    lang = i18n.request_lang(request)
    row = db.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
    if row is None or not security.verify_password(payload.current_password, row["password_hash"]):
        raise HTTPException(status_code=400, detail=i18n.tr(lang, "err_cur_pass_wrong"))
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail=i18n.tr(lang, "err_pass_same"))
    token = request.cookies.get(config.SESSION_COOKIE)
    with db:
        db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (security.hash_password(payload.new_password), user["id"]),
        )
        db.execute(
            "DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
            (user["id"], security.token_hash(token or "")),
        )
    return {"ok": True}


@router.post("/forgot")
def forgot_password(
    payload: ForgotPasswordIn, request: Request, background: BackgroundTasks, db: Db
) -> dict:
    lang = i18n.request_lang(request)
    key = f"forgot|{client_ip(request)}"
    if _is_blocked(key) or _send_blocked(key):
        raise HTTPException(status_code=429, detail=i18n.tr(lang, "err_rate_limit"))

    row = db.execute(
        "SELECT id, company_id, email, name, is_active FROM users WHERE email = ?",
        (payload.email,),
    ).fetchone()
    if row is not None and row["is_active"]:
        token = security.new_token()
        expires = security.utcnow() + timedelta(hours=1)
        with db:
            db.execute("DELETE FROM password_resets WHERE user_id = ?", (row["id"],))
            db.execute(
                "INSERT INTO password_resets (token_hash, user_id, email, created_at, expires_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    security.token_hash(token),
                    row["id"],
                    row["email"],
                    security.now_iso(),
                    security.iso(expires),
                ),
            )
        mailer.send_password_reset(
            row["email"],
            row["name"],
            token,
            company_id=row["company_id"],
            lang=lang,
            background=background,
        )
        _record_send(key)  # cuenta el envío: evita spam de reset y DoS del token
    else:
        _record_failure(key)
    return {"ok": True, "mail_sent": mailer.smtp_configured()}


@router.post("/reset")
def reset_password(payload: ResetPasswordIn, request: Request, db: Db) -> dict:
    lang = i18n.request_lang(request)
    key = f"reset|{client_ip(request)}"
    if _is_blocked(key):
        raise HTTPException(status_code=429, detail=i18n.tr(lang, "err_rate_limit"))

    row = db.execute(
        "SELECT * FROM password_resets WHERE token_hash = ?",
        (security.token_hash(payload.token),),
    ).fetchone()
    if row is None or row["used_at"]:
        _record_failure(key)
        raise HTTPException(status_code=400, detail=i18n.tr(lang, "err_reset_invalid"))

    expires = security.parse_iso(row["expires_at"])
    if expires is not None and expires < security.utcnow():
        raise HTTPException(status_code=400, detail=i18n.tr(lang, "err_reset_expired"))

    _clear_failures(key)
    with db:
        db.execute(
            "UPDATE users SET password_hash = ?, email_verified = 1 WHERE id = ?",
            (security.hash_password(payload.password), row["user_id"]),
        )
        db.execute(
            "UPDATE password_resets SET used_at = ? WHERE token_hash = ?",
            (security.now_iso(), row["token_hash"]),
        )
        db.execute(
            "DELETE FROM password_resets WHERE user_id = ? AND token_hash != ?",
            (row["user_id"], row["token_hash"]),
        )
        db.execute("DELETE FROM sessions WHERE user_id = ?", (row["user_id"],))
    return {"ok": True}
