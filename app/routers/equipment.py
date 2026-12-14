"""Equipment endpoints (scoped per company, admin-only mutations)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app import config, security
from app.deps import AdminUser, CurrentUser, Db, StaffUser
from app.models import EquipmentIn, EquipmentUpdateIn

router = APIRouter(prefix="/api", tags=["equipment"])

EQUIP_STATUS_LABELS = {
    "active": "Activo",
    "in_repair": "En reparación",
    "retired": "Retirado",
    "lost": "Perdido",
}

STATUS_ORDER = {"active": 0, "in_repair": 1, "lost": 2, "retired": 3}


def _serialize_equipment(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "company_id": row["company_id"],
        "name": row["name"],
        "serial_number": row["serial_number"],
        "purchase_date": row["purchase_date"],
        "warranty_until": row["warranty_until"],
        "status": row["status"],
        "status_label": EQUIP_STATUS_LABELS.get(row["status"], row["status"]),
        "assigned_to": row["assigned_to"],
        "assigned_name": row["assigned_name"],
        "assigned_email": row["assigned_email"],
        "category": row["category"],
        "notes": row["notes"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


EQUIPMENT_SELECT = """
SELECT e.id, e.company_id, e.name, e.serial_number, e.purchase_date,
       e.warranty_until, e.status, e.assigned_to, e.category, e.notes,
       e.created_at, e.updated_at,
       u.name AS assigned_name, u.email AS assigned_email
FROM equipment e
LEFT JOIN users u ON u.id = e.assigned_to
"""


@router.get("/equipment")
def list_equipment(user: StaffUser, db: Db, status: str | None = None, q: str | None = None) -> dict:
    company_id = user["company_id"]
    where = ["e.company_id = ?"]
    params: list[object] = [company_id]
    if status and status in ("active", "in_repair", "retired", "lost"):
        where.append("e.status = ?")
        params.append(status)
    if q:
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        where.append(
            "(e.name LIKE ? ESCAPE '\\' OR e.serial_number LIKE ? ESCAPE '\\' "
            "OR e.category LIKE ? ESCAPE '\\')"
        )
        params.extend([like, like, like])
    clause = " WHERE " + " AND ".join(where)
    rows = db.execute(
        EQUIPMENT_SELECT + clause + " ORDER BY e.name COLLATE NOCASE",
        params,
    ).fetchall()
    return {"items": [_serialize_equipment(row) for row in rows]}


@router.get("/equipment/{equipment_id}")
def get_equipment(equipment_id: int, user: StaffUser, db: Db) -> dict:
    row = db.execute(
        EQUIPMENT_SELECT + " WHERE e.id = ? AND e.company_id = ?",
        (equipment_id, user["company_id"]),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return {"equipment": _serialize_equipment(row)}


@router.post("/equipment", status_code=201)
def create_equipment(payload: EquipmentIn, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    now = security.now_iso()
    if payload.assigned_to is not None:
        owner = db.execute(
            "SELECT id FROM users WHERE id = ? AND company_id = ? AND is_active = 1",
            (payload.assigned_to, company_id),
        ).fetchone()
        if owner is None:
            raise HTTPException(status_code=400, detail="El usuario asignado no existe o no está activo")
    with db:
        cur = db.execute(
            "INSERT INTO equipment (company_id, name, serial_number, purchase_date, "
            "warranty_until, status, assigned_to, category, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                company_id,
                payload.name,
                payload.serial_number,
                payload.purchase_date,
                payload.warranty_until,
                payload.status,
                payload.assigned_to,
                payload.category,
                payload.notes,
                now,
                now,
            ),
        )
    row = db.execute(
        EQUIPMENT_SELECT + " WHERE e.id = ?", (int(cur.lastrowid),)
    ).fetchone()
    return {"equipment": _serialize_equipment(row)}


@router.patch("/equipment/{equipment_id}")
def update_equipment(
    equipment_id: int, payload: EquipmentUpdateIn, admin: AdminUser, db: Db
) -> dict:
    company_id = admin["company_id"]
    row = db.execute(
        "SELECT id FROM equipment WHERE id = ? AND company_id = ?",
        (equipment_id, company_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")

    if payload.assigned_to is not None:
        owner = db.execute(
            "SELECT id FROM users WHERE id = ? AND company_id = ? AND is_active = 1",
            (payload.assigned_to, company_id),
        ).fetchone()
        if owner is None:
            raise HTTPException(status_code=400, detail="El usuario asignado no existe o no está activo")

    provided = payload.model_fields_set
    updates: list[str] = []
    params: list[object] = []
    mapping = {
        "name": lambda v: v,
        "serial_number": lambda v: v,
        "purchase_date": lambda v: v,
        "warranty_until": lambda v: v,
        "status": lambda v: v,
        "assigned_to": lambda v: v,
        "category": lambda v: v,
        "notes": lambda v: v,
    }
    for field, transform in mapping.items():
        if field in provided:
            updates.append(f"{field} = ?")
            params.append(transform(getattr(payload, field)))

    if not updates:
        raise HTTPException(status_code=400, detail="No hay campos para actualizar")

    updates.append("updated_at = ?")
    params.append(security.now_iso())
    params.extend([equipment_id, company_id])

    with db:
        db.execute(
            f"UPDATE equipment SET {', '.join(updates)} WHERE id = ? AND company_id = ?",
            params,
        )

    fresh = db.execute(
        EQUIPMENT_SELECT + " WHERE e.id = ? AND e.company_id = ?",
        (equipment_id, company_id),
    ).fetchone()
    return {"equipment": _serialize_equipment(fresh)}


@router.delete("/equipment/{equipment_id}")
def delete_equipment(equipment_id: int, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    row = db.execute(
        "SELECT id FROM equipment WHERE id = ? AND company_id = ?",
        (equipment_id, company_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    with db:
        db.execute(
            "DELETE FROM equipment WHERE id = ? AND company_id = ?",
            (equipment_id, company_id),
        )
    return {"ok": True}
