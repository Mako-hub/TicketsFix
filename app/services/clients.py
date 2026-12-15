"""Clientes del técnico (empresa de servicios) y su vínculo con el portal."""

from __future__ import annotations

import sqlite3

from fastapi import HTTPException

from app.security import now_iso

CLIENT_SELECT = """
SELECT c.id, c.company_id, c.name, c.contact_name, c.phone, c.email, c.address,
       c.notes, c.requester_id, c.created_at, c.updated_at,
       (SELECT COUNT(*) FROM equipment e WHERE e.client_id = c.id) AS equipment_count,
       (SELECT COUNT(*) FROM tickets t WHERE t.client_id = c.id
         AND t.status IN ('open', 'in_progress', 'waiting')) AS open_tickets,
       (SELECT COUNT(*) FROM tickets t WHERE t.client_id = c.id) AS tickets_total,
       (SELECT MAX(t.last_activity_at) FROM tickets t WHERE t.client_id = c.id)
         AS last_ticket_at
FROM clients c
"""


def serialize_client(row: sqlite3.Row) -> dict:
    keys = row.keys()
    return {
        "id": row["id"],
        "company_id": row["company_id"],
        "name": row["name"],
        "contact_name": row["contact_name"] if "contact_name" in keys else None,
        "phone": row["phone"] if "phone" in keys else None,
        "email": row["email"] if "email" in keys else None,
        "address": row["address"] if "address" in keys else None,
        "notes": row["notes"] if "notes" in keys else None,
        "requester_id": row["requester_id"] if "requester_id" in keys else None,
        "equipment_count": row["equipment_count"] if "equipment_count" in keys else 0,
        "open_tickets": row["open_tickets"] if "open_tickets" in keys else 0,
        "tickets_total": row["tickets_total"] if "tickets_total" in keys else 0,
        "last_ticket_at": row["last_ticket_at"] if "last_ticket_at" in keys else None,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def load_client(conn: sqlite3.Connection, company_id: int, client_id: int) -> sqlite3.Row:
    row = conn.execute(
        CLIENT_SELECT + " WHERE c.id = ? AND c.company_id = ?",
        (client_id, company_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return row


def find_or_create_for_user(conn: sqlite3.Connection, user: dict) -> sqlite3.Row:
    """Devuelve el cliente asociado a un usuario del portal (lo crea si falta).

    Permite que un cliente con cuenta vea y adjunte sus propios equipos sin que
    el técnico tenga que duplicar la ficha a mano.
    """
    company_id = int(user["company_id"])
    row = conn.execute(
        "SELECT id FROM clients WHERE company_id = ? AND requester_id = ?",
        (company_id, user["id"]),
    ).fetchone()
    if row is not None:
        return load_client(conn, company_id, int(row["id"]))

    now = now_iso()
    with conn:
        try:
            cur = conn.execute(
                "INSERT INTO clients (company_id, name, contact_name, email, requester_id, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    company_id,
                    user["name"],
                    user["name"],
                    user.get("email"),
                    user["id"],
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            # Otra petición creó la ficha a la vez (índice único company_id+requester_id).
            cur = None
    if cur is not None and cur.lastrowid:
        return load_client(conn, company_id, int(cur.lastrowid))
    row = conn.execute(
        "SELECT id FROM clients WHERE company_id = ? AND requester_id = ?",
        (company_id, user["id"]),
    ).fetchone()
    if row is None:  # pragma: no cover - defensa ante datos incoherentes
        raise HTTPException(status_code=409, detail="err_client_conflict")
    return load_client(conn, company_id, int(row["id"]))
