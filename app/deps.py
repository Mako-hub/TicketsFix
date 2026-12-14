"""Shared FastAPI dependencies: DB, current user, role guards, tenant isolation."""

from __future__ import annotations

import sqlite3
from typing import Annotated, Iterator

from fastapi import Depends, HTTPException, Request, status

from app import config, security
from app.db import get_db

Db = Annotated[sqlite3.Connection, Depends(get_db)]


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def current_user(request: Request, db: Db) -> dict:
    token = request.cookies.get(config.SESSION_COOKIE)
    row = security.session_from_token(db, token)
    if row is None or not row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión no válida o expirada",
        )
    if not row["company_active"] and not row["is_superadmin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El acceso de esta empresa está suspendido. Contacta con soporte.",
        )
    return {
        "id": row["user_id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
        "title": row["title"],
        "avatar_color": row["avatar_color"],
        "company_id": row["company_id"],
        "company_name": row["company_name"],
        "company_slug": row["company_slug"],
        "is_superadmin": bool(row["is_superadmin"]),
        "csrf_token": row["csrf_token"],
    }


CurrentUser = Annotated[dict, Depends(current_user)]


def staff_user(user: CurrentUser) -> dict:
    if user["role"] not in ("admin", "agent"):
        raise HTTPException(status_code=403, detail="Necesitas permisos de agente")
    return user


StaffUser = Annotated[dict, Depends(staff_user)]


def admin_user(user: CurrentUser) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Necesitas permisos de administrador")
    return user


AdminUser = Annotated[dict, Depends(admin_user)]


def superadmin_user(user: CurrentUser) -> dict:
    if not user["is_superadmin"]:
        raise HTTPException(
            status_code=403, detail="Solo el administrador de la plataforma puede hacer esto"
        )
    return user


SuperAdmin = Annotated[dict, Depends(superadmin_user)]


TICKET_SELECT = """
SELECT t.id, t.company_id, t.ref, t.subject, t.description, t.status, t.priority, t.source,
       t.category_id, t.client_id, t.requester_id, t.assignee_id, t.equipment_id,
       t.created_at, t.updated_at, t.last_activity_at,
       t.first_response_at, t.resolved_at, t.closed_at,
       t.response_due_at, t.resolution_due_at,
       c.name AS category_name, c.color AS category_color,
       r.name AS requester_name, r.email AS requester_email,
       r.avatar_color AS requester_color,
       a.name AS assignee_name, a.email AS assignee_email,
       a.avatar_color AS assignee_color,
       cl.name AS client_name, cl.contact_name AS client_contact,
       cl.phone AS client_phone, cl.email AS client_email,
       e.name AS equipment_name, e.asset_tag AS equipment_tag,
       e.kind AS equipment_kind, e.brand AS equipment_brand,
       e.model AS equipment_model, e.serial_number AS equipment_serial,
       e.prontofix_id AS equipment_prontofix_id,
       e.client_id AS equipment_client_id
FROM tickets t
LEFT JOIN categories c ON c.id = t.category_id
JOIN users r ON r.id = t.requester_id
LEFT JOIN users a ON a.id = t.assignee_id
LEFT JOIN clients cl ON cl.id = t.client_id
LEFT JOIN equipment e ON e.id = t.equipment_id
"""


def load_ticket(db: sqlite3.Connection, ticket_id: int, user: dict) -> sqlite3.Row:
    # El filtro por empresa va en la consulta: un ID de otra empresa se
    # comporta como inexistente, no como prohibido (no filtra su existencia).
    row = db.execute(
        TICKET_SELECT + " WHERE t.id = ? AND t.company_id = ?",
        (ticket_id, user["company_id"]),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    if user["role"] == "requester":
        own_client = db.execute(
            "SELECT id FROM clients WHERE company_id = ? AND requester_id = ?",
            (user["company_id"], user["id"]),
        ).fetchone()
        allowed = row["requester_id"] == user["id"] or (
            own_client is not None and row["client_id"] == own_client["id"]
        )
        if not allowed:
            raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return row


def can_manage_ticket(user: dict, ticket: sqlite3.Row) -> bool:
    return user["role"] in ("admin", "agent") or ticket["requester_id"] == user["id"]


def public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "title": user["title"],
        "avatar_color": user["avatar_color"],
        "company_id": user.get("company_id"),
        "is_superadmin": bool(user.get("is_superadmin")),
    }


def public_company(user: dict) -> dict:
    return {
        "id": user.get("company_id"),
        "name": user.get("company_name"),
        "slug": user.get("company_slug"),
    }
