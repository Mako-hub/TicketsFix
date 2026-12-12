"""Envío de correo real por SMTP.

Cada mensaje queda registrado en ``email_outbox``. Si hay SMTP configurado se
envía de verdad y se marca como ``sent``; si no, queda ``queued`` para poder
diagnosticar sin perder el contenido.
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from app import config, i18n, security
from app.db import connect


def smtp_configured() -> bool:
    return bool(config.SMTP_HOST)


def _log_outbox(
    to_email: str, subject: str, body: str, status: str = "queued",
    company_id: int | None = None,
) -> int:
    conn = connect()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO email_outbox (company_id, to_email, subject, body, status, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (company_id, to_email, subject, body, status, security.now_iso()),
            )
            return int(cur.lastrowid)
    finally:
        conn.close()


def _mark_sent(outbox_id: int) -> None:
    conn = connect()
    try:
        with conn:
            conn.execute("UPDATE email_outbox SET status = 'sent' WHERE id = ?", (outbox_id,))
    finally:
        conn.close()


def _deliver_smtp(to_email: str, subject: str, body: str) -> bool:
    if not smtp_configured():
        return False

    message = EmailMessage()
    message["From"] = f"{config.APP_NAME} <{config.SMTP_FROM}>"
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    try:
        if config.SMTP_TLS == "ssl":
            server = smtplib.SMTP_SSL(
                config.SMTP_HOST,
                config.SMTP_PORT,
                timeout=10,
                context=ssl.create_default_context(),
            )
        else:
            server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10)
            if config.SMTP_TLS == "starttls":
                server.starttls(context=ssl.create_default_context())
        try:
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(message)
        finally:
            try:
                server.quit()
            except Exception:  # noqa: BLE001 - cierre best-effort
                pass
    except Exception as error:  # noqa: BLE001 - un fallo de correo no debe romper el alta
        print(f"[mail] no se pudo enviar a {to_email}: {error}")
        return False
    return True


def deliver_outbox(outbox_id: int) -> bool:
    """Envía por SMTP un correo previamente registrado en email_outbox (para BackgroundTasks)."""
    if not outbox_id or not smtp_configured():
        return False
    conn = connect()
    try:
        row = conn.execute(
            "SELECT id, to_email, subject, body, status FROM email_outbox WHERE id = ?",
            (outbox_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None or row["status"] == "sent":
        return False
    if _deliver_smtp(row["to_email"], row["subject"], row["body"]):
        _mark_sent(outbox_id)
        return True
    return False


def send_email(
    to_email: str, subject: str, body: str, *, company_id: int | None = None
) -> bool:
    """Envía un correo de texto. Devuelve True si el servidor SMTP lo aceptó."""
    outbox_id = _log_outbox(to_email, subject, body, company_id=company_id)
    if not smtp_configured():
        print(f"[mail] SMTP sin configurar; mensaje guardado en outbox #{outbox_id}")
        return False

    if not _deliver_smtp(to_email, subject, body):
        return False

    _mark_sent(outbox_id)
    return True


def send_verification(
    to_email: str,
    name: str,
    token: str,
    *,
    company_id: int | None = None,
    company_name: str | None = None,
    lang: str = "es",
) -> bool:
    code = i18n.pick_lang(explicit=lang)
    link = f"{config.PUBLIC_URL}/api/auth/verify?token={token}&lang={code}"
    workspace = i18n.tr(code, "verify_workspace", company=company_name) if company_name else ""
    body = i18n.tr(
        code,
        "verify_body",
        name=name,
        app=config.APP_NAME,
        workspace=workspace,
        link=link,
        hours=config.VERIFY_HOURS,
    )
    return send_email(
        to_email,
        i18n.tr(code, "verify_subject", app=config.APP_NAME),
        body,
        company_id=company_id,
    )


def send_invitation(
    to_email: str,
    name: str,
    company_name: str,
    role_label: str,
    *,
    company_id: int | None = None,
    lang: str = "es",
) -> bool:
    code = i18n.pick_lang(explicit=lang)
    body = i18n.tr(
        code,
        "invite_body",
        name=name,
        company=company_name,
        app=config.APP_NAME,
        role=role_label,
        url=config.PUBLIC_URL,
        email=to_email,
    )
    return send_email(
        to_email,
        i18n.tr(code, "invite_subject", company=company_name, app=config.APP_NAME),
        body,
        company_id=company_id,
    )


def send_invitation_link(
    to_email: str,
    name: str,
    company_name: str,
    role_label: str,
    token: str,
    *,
    company_id: int | None = None,
    lang: str = "es",
) -> bool:
    code = i18n.pick_lang(explicit=lang)
    link = f"{config.PUBLIC_URL}/#/reset?token={token}"
    body = i18n.tr(
        code,
        "invite_link_body",
        name=name,
        company=company_name,
        app=config.APP_NAME,
        role=role_label,
        link=link,
    )
    return send_email(
        to_email,
        i18n.tr(code, "invite_link_subject", company=company_name, app=config.APP_NAME),
        body,
        company_id=company_id,
    )


def send_password_reset(
    to_email: str,
    name: str,
    token: str,
    *,
    company_id: int | None = None,
    lang: str = "es",
) -> bool:
    code = i18n.pick_lang(explicit=lang)
    link = f"{config.PUBLIC_URL}/#/reset?token={token}"
    body = i18n.tr(
        code,
        "reset_body",
        name=name,
        app=config.APP_NAME,
        link=link,
    )
    return send_email(
        to_email,
        i18n.tr(code, "reset_subject", app=config.APP_NAME),
        body,
        company_id=company_id,
    )
