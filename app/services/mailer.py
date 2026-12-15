"""Envío de correo real por SMTP.

Cada mensaje queda registrado en ``email_outbox``. Si hay SMTP configurado se
envía de verdad y se marca como ``sent``; si no, queda ``queued`` para poder
diagnosticar sin perder el contenido.
"""

from __future__ import annotations

import html
import logging
import re
import smtplib
import ssl
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from app import config, i18n, security
from app.db import connect

logger = logging.getLogger("ticketsfix.mailer")
_URL_RE = re.compile(r"(https?://[^\s<>]+)")


def _render_html(subject: str, body: str) -> str:
    """Convierte el texto plano en un HTML limpio (sin adjuntos ni imágenes externas)."""
    paragraphs: list[str] = []
    for block in body.strip().split("\n\n"):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        # Si el bloque es únicamente una URL, se muestra como botón ámbar clicable.
        if len(lines) == 1 and _URL_RE.fullmatch(lines[0]):
            url = html.escape(lines[0], quote=True)
            paragraphs.append(
                '<p style="margin:20px 0;">'
                f'<a href="{url}" style="display:inline-block;padding:12px 22px;'
                "background:#f59e0b;color:#07090e;text-decoration:none;font-weight:700;"
                'border-radius:10px;font-size:14px;">'
                f"{html.escape(subject)}</a></p>"
                '<p style="margin:0 0 16px;font-size:12px;color:#64748b;word-break:break-all;">'
                f'<a href="{url}" style="color:#d97706;">{url}</a></p>'
            )
            continue
        escaped = "<br>".join(
            _URL_RE.sub(
                lambda m: (
                    f'<a href="{html.escape(m.group(1), quote=True)}" '
                    f'style="color:#d97706;word-break:break-all;">'
                    f"{html.escape(m.group(1))}</a>"
                ),
                html.escape(line),
            )
            for line in lines
        )
        paragraphs.append(f'<p style="margin:0 0 14px;line-height:1.6;">{escaped}</p>')

    content = "\n".join(paragraphs)
    return (
        "<!doctype html><html><body style=\"margin:0;padding:24px;background:#f8fafc;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;"
        'color:#0f172a;font-size:15px;">'
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;'
        'border:1px solid #e2e8f0;border-radius:14px;overflow:hidden;">'
        '<div style="background:#07090e;padding:18px 24px;border-bottom:3px solid #f59e0b;">'
        f'<strong style="color:#f8fafc;font-size:16px;letter-spacing:-0.01em;">'
        f"{html.escape(config.APP_NAME)}</strong>"
        '<span style="color:#94a3b8;font-size:12px;margin-left:8px;">makotech.ch</span>'
        "</div>"
        f'<div style="padding:24px;">{content}</div>'
        "</div></body></html>"
    )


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


def _mark_failed(outbox_id: int) -> None:
    conn = connect()
    try:
        with conn:
            conn.execute("UPDATE email_outbox SET status = 'failed' WHERE id = ?", (outbox_id,))
    finally:
        conn.close()


def _deliver_smtp(to_email: str, subject: str, body: str) -> bool:
    if not smtp_configured():
        return False

    sender_domain = (
        config.SMTP_FROM.split("@", 1)[1] if "@" in config.SMTP_FROM else "ticketsfix.local"
    )
    message = EmailMessage()
    message["From"] = f"{config.APP_NAME} <{config.SMTP_FROM}>"
    message["To"] = to_email
    message["Reply-To"] = config.SUPPORT_EMAIL
    message["Subject"] = subject
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain=sender_domain)
    message.set_content(body, subtype="plain", charset="utf-8", cte="quoted-printable")
    message.add_alternative(
        _render_html(subject, body),
        subtype="html",
        charset="utf-8",
        cte="quoted-printable",
    )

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
    except Exception:  # noqa: BLE001 - un fallo de correo no debe romper el alta
        logger.exception("No se pudo enviar correo SMTP a %s", to_email)
        return False
    return True


DELIVERY_ATTEMPTS = 3
DELIVERY_BACKOFF = (1.0, 3.0)  # segundos entre intentos


def deliver_outbox(outbox_id: int) -> bool:
    """Envía por SMTP con reintentos; marca ``failed`` si todos fallan.

    Sin esto, un fallo puntual de SMTP dejaba el correo en ``queued`` para
    siempre sin que nadie se enterara.
    """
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
    if row is None or row["status"] in ("sent", "failed"):
        return False
    for attempt in range(DELIVERY_ATTEMPTS):
        if _deliver_smtp(row["to_email"], row["subject"], row["body"]):
            _mark_sent(outbox_id)
            return True
        if attempt < DELIVERY_ATTEMPTS - 1:
            logger.warning(
                "Reintento %d/%d para outbox #%d", attempt + 2, DELIVERY_ATTEMPTS, outbox_id
            )
            time.sleep(DELIVERY_BACKOFF[attempt])
    _mark_failed(outbox_id)
    logger.error("Outbox #%d marcado como failed tras %d intentos", outbox_id, DELIVERY_ATTEMPTS)
    return False


def recover_stale_queued(minutes: int = 5, limit: int = 50) -> int:
    """Reenvía correos ``queued`` antiguos (caída entre el commit y el envío)."""
    if not smtp_configured():
        return 0
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime(
        "%Y-%m-%dT%H:%M:%S"
    )
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id FROM email_outbox WHERE status = 'queued' AND created_at <= ? "
            "ORDER BY created_at LIMIT ?",
            (cutoff, limit),
        ).fetchall()
    finally:
        conn.close()
    sent = 0
    for row in rows:
        if deliver_outbox(int(row[0])):
            sent += 1
    if sent:
        logger.info("Recuperados %d correo(s) pendiente(s) al arrancar", sent)
    return sent


def send_email(
    to_email: str,
    subject: str,
    body: str,
    *,
    company_id: int | None = None,
    background=None,
) -> bool:
    """Registra en outbox y entrega por SMTP (en segundo plano si se pasa BackgroundTasks)."""
    outbox_id = _log_outbox(to_email, subject, body, company_id=company_id)
    if not smtp_configured():
        logger.info("SMTP sin configurar; mensaje guardado en outbox #%d", outbox_id)
        return False

    if background is not None:
        background.add_task(deliver_outbox, outbox_id)
        return True

    return deliver_outbox(outbox_id)


def send_verification(
    to_email: str,
    name: str,
    token: str,
    *,
    company_id: int | None = None,
    company_name: str | None = None,
    lang: str = "es",
    background=None,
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
        background=background,
    )


def send_invitation(
    to_email: str,
    name: str,
    company_name: str,
    role_label: str,
    *,
    company_id: int | None = None,
    lang: str = "es",
    background=None,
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
        background=background,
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
    background=None,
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
        background=background,
    )


def send_password_reset(
    to_email: str,
    name: str,
    token: str,
    *,
    company_id: int | None = None,
    lang: str = "es",
    background=None,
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
        background=background,
    )
