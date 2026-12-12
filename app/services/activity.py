"""Audit trail, notifications and the simulated email outbox."""

from __future__ import annotations

import json
import sqlite3

from app.security import now_iso


def add_event(
    conn: sqlite3.Connection,
    ticket_id: int,
    actor_id: int | None,
    event_type: str,
    *,
    field: str | None = None,
    old_value: object = None,
    new_value: object = None,
    meta: dict | None = None,
) -> None:
    def _stringify(value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    conn.execute(
        "INSERT INTO ticket_events (ticket_id, actor_id, type, field, old_value, new_value, "
        "meta, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            ticket_id,
            actor_id,
            event_type,
            field,
            _stringify(old_value),
            _stringify(new_value),
            json.dumps(meta or {}, ensure_ascii=False),
            now_iso(),
        ),
    )


def notify(
    conn: sqlite3.Connection,
    user_id: int | None,
    ticket_id: int | None,
    notification_type: str,
    message: str,
    *,
    actor_id: int | None = None,
) -> None:
    if not user_id or user_id == actor_id:
        return
    conn.execute(
        "INSERT INTO notifications (user_id, ticket_id, type, message, is_read, created_at) "
        "VALUES (?, ?, ?, ?, 0, ?)",
        (user_id, ticket_id, notification_type, message, now_iso()),
    )


def notify_staff(
    conn: sqlite3.Connection,
    company_id: int,
    ticket_id: int,
    message: str,
    *,
    actor_id: int | None = None,
    notification_type: str = "ticket_created",
) -> None:
    rows = conn.execute(
        "SELECT id FROM users WHERE company_id = ? AND role IN ('admin', 'agent') "
        "AND is_active = 1",
        (company_id,),
    ).fetchall()
    for row in rows:
        notify(conn, row["id"], ticket_id, notification_type, message, actor_id=actor_id)


def enqueue_email(
    conn: sqlite3.Connection,
    to_email: str | None,
    subject: str,
    body: str,
    *,
    company_id: int | None = None,
) -> int | None:
    if not to_email:
        return None
    cur = conn.execute(
        "INSERT INTO email_outbox (company_id, to_email, subject, body, status, created_at) "
        "VALUES (?, ?, ?, ?, 'queued', ?)",
        (company_id, to_email, subject, body, now_iso()),
    )
    return int(cur.lastrowid)
