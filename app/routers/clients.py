"""Clientes del técnico: personas o empresas atendidas por la empresa."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, HTTPException

from app.deps import CurrentUser, Db, StaffUser
from app.models import ClientIn, ClientUpdateIn
from app.security import now_iso
from app.services import clients as clients_service

router = APIRouter(prefix="/api", tags=["clients"])


def _serialize(row: sqlite3.Row) -> dict:
    return clients_service.serialize_client(row)


@router.get("/clients")
def list_clients(
    user: StaffUser, db: Db, q: str | None = None, limit: int = 500
) -> dict:
    company_id = user["company_id"]
    capped = min(2000, max(1, limit))
    where = ["c.company_id = ?"]
    params: list[object] = [company_id]
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        where.append(
            "(c.name LIKE ? ESCAPE '\\' OR c.contact_name LIKE ? ESCAPE '\\' "
            "OR c.phone LIKE ? ESCAPE '\\' OR c.email LIKE ? ESCAPE '\\')"
        )
        params.extend([like, like, like, like])
    rows = db.execute(
        clients_service.CLIENT_SELECT
        + " WHERE "
        + " AND ".join(where)
        + " ORDER BY c.name COLLATE NOCASE LIMIT ?",
        [*params, capped],
    ).fetchall()
    return {"items": [_serialize(row) for row in rows]}


@router.get("/clients/me")
def my_client(user: CurrentUser, db: Db) -> dict:
    """Ficha del cliente asociada al usuario del portal (se crea si falta)."""
    if user["role"] in ("admin", "agent"):
        raise HTTPException(status_code=400, detail="Solo para clientes del portal")
    row = clients_service.find_or_create_for_user(db, user)
    return {"client": _serialize(row)}


@router.get("/clients/{client_id}")
def get_client(client_id: int, user: StaffUser, db: Db) -> dict:
    row = clients_service.load_client(db, user["company_id"], client_id)
    equipment = db.execute(
        "SELECT id, name, asset_tag, kind, brand, model, serial_number, prontofix_id, status"
        " FROM equipment WHERE company_id = ? AND client_id = ?"
        " ORDER BY name COLLATE NOCASE",
        (user["company_id"], client_id),
    ).fetchall()
    tickets = db.execute(
        "SELECT id, ref, subject, status, priority, created_at, last_activity_at"
        " FROM tickets WHERE company_id = ? AND client_id = ?"
        " ORDER BY last_activity_at DESC LIMIT 10",
        (user["company_id"], client_id),
    ).fetchall()
    return {
        "client": _serialize(row),
        "equipment": [dict(item) for item in equipment],
        "tickets": [dict(item) for item in tickets],
    }


@router.post("/clients", status_code=201)
def create_client(payload: ClientIn, user: StaffUser, db: Db) -> dict:
    now = now_iso()
    with db:
        cur = db.execute(
            "INSERT INTO clients (company_id, name, contact_name, phone, email, address,"
            " notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user["company_id"],
                payload.name,
                payload.contact_name,
                payload.phone,
                payload.email,
                payload.address,
                payload.notes,
                now,
                now,
            ),
        )
    row = clients_service.load_client(db, user["company_id"], int(cur.lastrowid))
    return {"client": _serialize(row)}


@router.patch("/clients/{client_id}")
def update_client(client_id: int, payload: ClientUpdateIn, user: StaffUser, db: Db) -> dict:
    clients_service.load_client(db, user["company_id"], client_id)
    fields = {
        "name": payload.name,
        "contact_name": payload.contact_name,
        "phone": payload.phone,
        "email": payload.email,
        "address": payload.address,
        "notes": payload.notes,
    }
    provided = payload.model_fields_set
    updates: list[str] = []
    params: list[object] = []
    for field, value in fields.items():
        if field in provided:
            updates.append(f"{field} = ?")
            params.append(value)
    if not updates:
        raise HTTPException(status_code=400, detail="No hay campos para actualizar")
    updates.append("updated_at = ?")
    params.extend([now_iso(), client_id, user["company_id"]])
    with db:
        db.execute(
            f"UPDATE clients SET {', '.join(updates)} WHERE id = ? AND company_id = ?",
            params,
        )
    row = clients_service.load_client(db, user["company_id"], client_id)
    return {"client": _serialize(row)}


@router.delete("/clients/{client_id}")
def delete_client(client_id: int, user: StaffUser, db: Db) -> dict:
    clients_service.load_client(db, user["company_id"], client_id)
    with db:
        db.execute(
            "DELETE FROM clients WHERE id = ? AND company_id = ?",
            (client_id, user["company_id"]),
        )
    return {"ok": True}
