"""Superadmin platform endpoints: gestionar empresas registradas."""

from __future__ import annotations

import secrets
import sqlite3

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from app import config, i18n, security
from app.deps import Db, SuperAdmin
from app.models import CompanyCreateIn, CompanyUpdateIn
from app.services import mailer, tenants
from app.services.tickets import ACTIVE_STATUSES

router = APIRouter(prefix="/api/platform", tags=["platform"])


def _serialize_company(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "slug": row["slug"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
        "users_count": row["users_count"],
        "tickets_count": row["tickets_count"],
        "open_tickets": row["open_tickets"],
        "admin_name": row["admin_name"],
        "admin_email": row["admin_email"],
    }


COMPANY_LIST_SQL = (
    "SELECT c.id, c.name, c.slug, c.is_active, c.created_at, "
    "(SELECT COUNT(*) FROM users u WHERE u.company_id = c.id) AS users_count, "
    "(SELECT COUNT(*) FROM tickets t WHERE t.company_id = c.id) AS tickets_count, "
    "(SELECT COUNT(*) FROM tickets t WHERE t.company_id = c.id "
    f"AND t.status IN ({','.join('?' * len(ACTIVE_STATUSES))})) AS open_tickets, "
    "(SELECT u.name FROM users u WHERE u.company_id = c.id AND u.role = 'admin' "
    "ORDER BY u.id LIMIT 1) AS admin_name, "
    "(SELECT u.email FROM users u WHERE u.company_id = c.id AND u.role = 'admin' "
    "ORDER BY u.id LIMIT 1) AS admin_email "
    "FROM companies c"
)


@router.get("/companies")
def list_companies(_admin: SuperAdmin, db: Db) -> dict:
    rows = db.execute(
        COMPANY_LIST_SQL + " ORDER BY c.is_active DESC, c.id ASC",
        list(ACTIVE_STATUSES),
    ).fetchall()
    items = [_serialize_company(r) for r in rows]
    return {
        "items": items,
        "summary": {
            "companies_total": len(items),
            "companies_active": sum(1 for item in items if item["is_active"]),
            "users_total": sum(item["users_count"] for item in items),
            "tickets_total": sum(item["tickets_count"] for item in items),
        },
    }


@router.post("/companies", status_code=201)
def create_company(
    payload: CompanyCreateIn,
    request: Request,
    background: BackgroundTasks,
    _admin: SuperAdmin,
    db: Db,
) -> dict:
    lang = i18n.request_lang(request)
    existing = db.execute(
        "SELECT id FROM users WHERE email = ?", (payload.admin_email,)
    ).fetchone()
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un usuario registrado con ese email.",
        )

    password = payload.admin_password or secrets.token_urlsafe(12)
    with db:
        company = tenants.create_company(db, payload.name)
        company_id = int(company["id"])
        tenants.seed_defaults(
            db, company_id, company["name"], support_email=payload.admin_email, lang=lang
        )
        db.execute(
            "INSERT INTO users (company_id, email, name, password_hash, role, title, "
            "avatar_color, is_active, is_superadmin, email_verified, created_at) "
            "VALUES (?, ?, ?, ?, 'admin', ?, '#6366f1', 1, 0, 1, ?)",
            (
                company_id,
                payload.admin_email,
                payload.admin_name,
                security.hash_password(password),
                i18n.ROLE_LABELS.get(lang, i18n.ROLE_LABELS["es"])["admin"],
                security.now_iso(),
            ),
        )

    mailer.send_invitation(
        payload.admin_email,
        payload.admin_name,
        company["name"],
        i18n.ROLE_LABELS.get(lang, i18n.ROLE_LABELS["es"])["admin"],
        company_id=company_id,
        lang=lang,
        background=background,
    )

    row = db.execute(
        COMPANY_LIST_SQL + " WHERE c.id = ?",
        [*ACTIVE_STATUSES, company_id],
    ).fetchone()
    result = {"company": _serialize_company(row)}
    if not payload.admin_password:
        result["generated_password"] = password
    return result


@router.patch("/companies/{company_id}")
def update_company(
    company_id: int, payload: CompanyUpdateIn, admin: SuperAdmin, db: Db
) -> dict:
    row = db.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")

    provided = payload.model_fields_set
    if company_id == admin["company_id"] and "is_active" in provided and payload.is_active is False:
        raise HTTPException(
            status_code=400, detail="No puedes suspender tu propia empresa"
        )

    updates: list[str] = []
    params: list[object] = []
    if "name" in provided and payload.name is not None:
        updates.append("name = ?")
        params.append(payload.name)
    if "is_active" in provided and payload.is_active is not None:
        updates.append("is_active = ?")
        params.append(1 if payload.is_active else 0)

    if updates:
        params.append(company_id)
        with db:
            db.execute(f"UPDATE companies SET {', '.join(updates)} WHERE id = ?", params)
            if "name" in provided and payload.name is not None:
                db.execute(
                    "INSERT INTO settings (company_id, key, value) VALUES (?, 'site_name', ?) "
                    "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value",
                    (company_id, payload.name),
                )
            if "is_active" in provided and payload.is_active is False:
                # Cerrar sesiones activas de usuarios no superadmin de esa empresa.
                db.execute(
                    "DELETE FROM sessions WHERE user_id IN ("
                    "SELECT id FROM users WHERE company_id = ? AND is_superadmin = 0)",
                    (company_id,),
                )

    fresh = db.execute(
        COMPANY_LIST_SQL + " WHERE c.id = ?",
        [*ACTIVE_STATUSES, company_id],
    ).fetchone()
    return {"company": _serialize_company(fresh)}


@router.delete("/companies/{company_id}")
def delete_company(company_id: int, admin: SuperAdmin, db: Db) -> dict:
    """Elimina definitivamente una empresa y todos sus datos y archivos adjuntos."""
    row = db.execute("SELECT id, name FROM companies WHERE id = ?", (company_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    if company_id == admin["company_id"]:
        raise HTTPException(
            status_code=400, detail="No puedes eliminar tu propia empresa"
        )

    files = [
        r["stored_name"]
        for r in db.execute(
            "SELECT a.stored_name FROM attachments a "
            "JOIN tickets t ON t.id = a.ticket_id WHERE t.company_id = ?",
            (company_id,),
        ).fetchall()
    ]

    with db:
        db.execute("DELETE FROM equipment WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM clients WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM email_outbox WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM tickets WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM categories WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM sla_policies WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM settings WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM users WHERE company_id = ?", (company_id,))
        db.execute("DELETE FROM companies WHERE id = ?", (company_id,))

    for stored_name in files:
        path = config.UPLOAD_DIR / stored_name
        try:
            if path.is_file():
                path.unlink()
        except OSError:
            pass

    return {"ok": True, "deleted_files": len(files)}
