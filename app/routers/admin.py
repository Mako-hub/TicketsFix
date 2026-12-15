"""User, category, SLA, settings and observability endpoints (scoped per company)."""

from __future__ import annotations

import json
import sqlite3
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import Response

from app import config, i18n, security
from app.deps import AdminUser, CurrentUser, Db, StaffUser
from app.models import CategoryIn, SettingsIn, SlaPolicyIn, UserCreateIn, UserUpdateIn
from app.services import mailer
from app.services.tickets import ACTIVE_STATUSES, ALL_STATUSES, PRIORITIES, get_setting

router = APIRouter(prefix="/api", tags=["admin"])

AVATAR_PALETTE = [
    "#6366f1", "#f97316", "#10b981", "#ec4899", "#0ea5e9",
    "#8b5cf6", "#eab308", "#14b8a6", "#ef4444", "#84cc16",
]

ROLE_LABELS = {
    "admin": "Administrador",
    "agent": "Agente de soporte",
    "requester": "Solicitante",
}


def _serialize_user(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
        "title": row["title"],
        "avatar_color": row["avatar_color"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
        "assigned_active": row["assigned_active"] if "assigned_active" in row.keys() else 0,
        "requested_total": row["requested_total"] if "requested_total" in row.keys() else 0,
    }


def _active_admins(
    db: sqlite3.Connection, company_id: int, exclude_id: int | None = None
) -> int:
    if exclude_id:
        row = db.execute(
            "SELECT COUNT(*) FROM users WHERE company_id = ? AND role = 'admin' "
            "AND is_active = 1 AND id != ?",
            (company_id, exclude_id),
        ).fetchone()
    else:
        row = db.execute(
            "SELECT COUNT(*) FROM users WHERE company_id = ? AND role = 'admin' "
            "AND is_active = 1",
            (company_id,),
        ).fetchone()
    return row[0]


@router.get("/users")
def list_users(
    user: StaffUser, db: Db, role: str | None = None, active: str | None = None
) -> dict:
    company_id = user["company_id"]
    where = ["u.company_id = ?"]
    params: list[object] = [company_id]
    if role in ("admin", "agent", "requester"):
        where.append("u.role = ?")
        params.append(role)
    if active in ("0", "1"):
        where.append("u.is_active = ?")
        params.append(int(active))
    clause = " WHERE " + " AND ".join(where)
    rows = db.execute(
        "SELECT u.*, "
        "(SELECT COUNT(*) FROM tickets t WHERE t.assignee_id = u.id "
        "AND t.company_id = u.company_id "
        f"AND t.status IN ({','.join('?' * len(ACTIVE_STATUSES))})) AS assigned_active, "
        "(SELECT COUNT(*) FROM tickets t WHERE t.requester_id = u.id "
        "AND t.company_id = u.company_id) AS requested_total "
        "FROM users u" + clause + " ORDER BY u.is_active DESC, u.name COLLATE NOCASE",
        [*ACTIVE_STATUSES, *params],
    ).fetchall()
    return {"items": [_serialize_user(row) for row in rows]}


@router.post("/users", status_code=201)
def create_user(
    payload: UserCreateIn,
    request: Request,
    background: BackgroundTasks,
    admin: AdminUser,
    db: Db,
) -> dict:
    lang = i18n.request_lang(request)
    company_id = admin["company_id"]
    existing = db.execute("SELECT id FROM users WHERE email = ?", (payload.email,)).fetchone()
    if existing:
        raise HTTPException(status_code=409, detail="Ya existe un usuario con ese email")
    color = payload.avatar_color or AVATAR_PALETTE[
        (db.execute("SELECT COUNT(*) FROM users WHERE company_id = ?", (company_id,)).fetchone()[0])
        % len(AVATAR_PALETTE)
    ]
    name = payload.name.strip()
    invited_by_link = not bool(payload.password)
    raw_password = payload.password if payload.password else security.new_token()
    invite_token: str | None = None
    with db:
        cur = db.execute(
            "INSERT INTO users (company_id, email, name, password_hash, role, title, "
            "avatar_color, is_active, is_superadmin, email_verified, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0, 1, ?)",
            (
                company_id,
                payload.email,
                name,
                security.hash_password(raw_password),
                payload.role,
                (payload.title or "").strip() or None,
                color,
                security.now_iso(),
            ),
        )
        new_user_id = int(cur.lastrowid)
        if invited_by_link:
            invite_token = security.new_token()
            expires = security.utcnow() + timedelta(hours=48)
            db.execute(
                "INSERT INTO password_resets (token_hash, user_id, email, created_at, expires_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    security.token_hash(invite_token),
                    new_user_id,
                    payload.email,
                    security.now_iso(),
                    security.iso(expires),
                ),
            )
    role_map = i18n.ROLE_LABELS.get(lang, ROLE_LABELS)
    role_label = role_map.get(payload.role, payload.role)
    company_name = admin["company_name"] or config.APP_NAME
    if invited_by_link and invite_token:
        mailer.send_invitation_link(
            payload.email,
            name,
            company_name,
            role_label,
            invite_token,
            company_id=company_id,
            lang=lang,
            background=background,
        )
    else:
        mailer.send_invitation(
            payload.email,
            name,
            company_name,
            role_label,
            company_id=company_id,
            lang=lang,
            background=background,
        )
    row = db.execute("SELECT * FROM users WHERE id = ?", (new_user_id,)).fetchone()
    return {"user": _serialize_user(row), "invited_by_link": invited_by_link}


@router.patch("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdateIn, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    row = db.execute(
        "SELECT * FROM users WHERE id = ? AND company_id = ?", (user_id, company_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    provided = payload.model_fields_set

    if user_id == admin["id"] and "is_active" in provided and payload.is_active is False:
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta")

    losing_admin = row["role"] == "admin" and (
        ("role" in provided and payload.role != "admin")
        or ("is_active" in provided and payload.is_active is False)
    )
    if losing_admin and _active_admins(db, company_id, exclude_id=user_id) == 0:
        raise HTTPException(status_code=400, detail="Debe quedar al menos un administrador activo")

    if "email" in provided and payload.email:
        clash = db.execute(
            "SELECT id FROM users WHERE email = ? AND id != ?", (payload.email, user_id)
        ).fetchone()
        if clash:
            raise HTTPException(status_code=409, detail="Ya existe un usuario con ese email")

    updates: list[str] = []
    params: list[object] = []
    mapping = {
        "name": lambda v: v.strip(),
        "email": lambda v: v,
        "role": lambda v: v,
        "title": lambda v: (v or "").strip() or None,
        "avatar_color": lambda v: v,
        "is_active": lambda v: 1 if v else 0,
    }
    for field, transform in mapping.items():
        if field in provided:
            updates.append(f"{field} = ?")
            params.append(transform(getattr(payload, field)))
    reset_sessions = False
    if "password" in provided and payload.password:
        updates.append("password_hash = ?")
        params.append(security.hash_password(payload.password))
        reset_sessions = True

    if updates:
        params.extend([user_id, company_id])
        with db:
            db.execute(
                f"UPDATE users SET {', '.join(updates)} WHERE id = ? AND company_id = ?",
                params,
            )
            if reset_sessions:
                db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    fresh = db.execute(
        "SELECT * FROM users WHERE id = ? AND company_id = ?", (user_id, company_id)
    ).fetchone()
    return {"user": _serialize_user(fresh)}


@router.delete("/users/{user_id}")
def deactivate_user(user_id: int, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    row = db.execute(
        "SELECT * FROM users WHERE id = ? AND company_id = ?", (user_id, company_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta")
    if row["role"] == "admin" and _active_admins(db, company_id, exclude_id=user_id) == 0:
        raise HTTPException(status_code=400, detail="Debe quedar al menos un administrador activo")
    with db:
        db.execute(
            "UPDATE users SET is_active = 0 WHERE id = ? AND company_id = ?",
            (user_id, company_id),
        )
        db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    return {"ok": True}


# ---- Categories ------------------------------------------------------------


@router.get("/categories")
def list_categories(user: CurrentUser, db: Db) -> dict:
    include_inactive = user["role"] == "admin"
    extra = "" if include_inactive else " AND is_active = 1"
    rows = db.execute(
        "SELECT id, name, description, color, sort_order, is_active FROM categories "
        "WHERE company_id = ?" + extra + " ORDER BY sort_order, name",
        (user["company_id"],),
    ).fetchall()
    return {"items": [dict(row) | {"is_active": bool(row["is_active"])} for row in rows]}


@router.post("/categories", status_code=201)
def create_category(payload: CategoryIn, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    name = payload.name.strip()
    existing = db.execute(
        "SELECT id FROM categories WHERE company_id = ? AND name = ?",
        (company_id, name),
    ).fetchone()
    if existing:
        raise HTTPException(status_code=409, detail="Ya existe una categoría con ese nombre")
    with db:
        cur = db.execute(
            "INSERT INTO categories (company_id, name, description, color, sort_order, "
            "is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                company_id,
                name,
                (payload.description or "").strip() or None,
                payload.color,
                payload.sort_order,
                1 if payload.is_active else 0,
                security.now_iso(),
            ),
        )
    row = db.execute("SELECT * FROM categories WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"category": dict(row) | {"is_active": bool(row["is_active"])}}


@router.patch("/categories/{category_id}")
def update_category(category_id: int, payload: CategoryIn, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    row = db.execute(
        "SELECT id FROM categories WHERE id = ? AND company_id = ?",
        (category_id, company_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    name = payload.name.strip()
    clash = db.execute(
        "SELECT id FROM categories WHERE company_id = ? AND name = ? AND id != ?",
        (company_id, name, category_id),
    ).fetchone()
    if clash:
        raise HTTPException(status_code=409, detail="Ya existe una categoría con ese nombre")
    with db:
        db.execute(
            "UPDATE categories SET name = ?, description = ?, color = ?, sort_order = ?, "
            "is_active = ? WHERE id = ? AND company_id = ?",
            (
                name,
                (payload.description or "").strip() or None,
                payload.color,
                payload.sort_order,
                1 if payload.is_active else 0,
                category_id,
                company_id,
            ),
        )
    fresh = db.execute(
        "SELECT * FROM categories WHERE id = ? AND company_id = ?",
        (category_id, company_id),
    ).fetchone()
    return {"category": dict(fresh) | {"is_active": bool(fresh["is_active"])}}


@router.delete("/categories/{category_id}")
def deactivate_category(category_id: int, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    row = db.execute(
        "SELECT id FROM categories WHERE id = ? AND company_id = ?",
        (category_id, company_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    with db:
        db.execute(
            "UPDATE categories SET is_active = 0 WHERE id = ? AND company_id = ?",
            (category_id, company_id),
        )
    return {"ok": True}


# ---- SLA policies ----------------------------------------------------------


@router.get("/sla-policies")
def list_sla(user: CurrentUser, db: Db) -> dict:
    rows = db.execute(
        "SELECT * FROM sla_policies WHERE company_id = ? ORDER BY CASE priority "
        "WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END",
        (user["company_id"],),
    ).fetchall()
    return {"items": [dict(row) | {"is_active": bool(row["is_active"])} for row in rows]}


@router.put("/sla-policies/{priority}")
def upsert_sla(priority: str, payload: SlaPolicyIn, admin: AdminUser, db: Db) -> dict:
    if priority not in PRIORITIES:
        raise HTTPException(status_code=404, detail="Prioridad no válida")
    company_id = admin["company_id"]
    name = {
        "urgent": "Urgente",
        "high": "Alta",
        "normal": "Normal",
        "low": "Baja",
    }[priority]
    with db:
        db.execute(
            "INSERT INTO sla_policies (company_id, priority, name, first_response_minutes, "
            "resolution_minutes, is_active, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(company_id, priority) DO UPDATE SET name = excluded.name, "
            "first_response_minutes = excluded.first_response_minutes, "
            "resolution_minutes = excluded.resolution_minutes, "
            "is_active = excluded.is_active, updated_at = excluded.updated_at",
            (
                company_id,
                priority,
                name,
                payload.first_response_minutes,
                payload.resolution_minutes,
                1 if payload.is_active else 0,
                security.now_iso(),
            ),
        )
    row = db.execute(
        "SELECT * FROM sla_policies WHERE company_id = ? AND priority = ?",
        (company_id, priority),
    ).fetchone()
    return {"policy": dict(row) | {"is_active": bool(row["is_active"])}}


# ---- Settings, outbox and activity ----------------------------------------


@router.get("/settings")
def get_settings(admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    return {
        "site_name": get_setting(
            db, "site_name", admin["company_name"] or config.APP_NAME, company_id=company_id
        ),
        "support_email": get_setting(
            db, "support_email", config.SUPPORT_EMAIL, company_id=company_id
        ),
        "auto_assign": get_setting(db, "auto_assign", "0", company_id=company_id) == "1",
        "email_notifications": get_setting(
            db, "email_notifications", "1", company_id=company_id
        ) == "1",
        "allow_client_signup": get_setting(
            db, "allow_client_signup", "1", company_id=company_id
        ) == "1",
        "company_slug": admin.get("company_slug"),
    }


@router.put("/settings")
def update_settings(payload: SettingsIn, admin: AdminUser, db: Db) -> dict:
    company_id = admin["company_id"]
    site_name = payload.site_name.strip()
    provided = payload.model_fields_set
    with db:
        db.execute(
            "INSERT INTO settings (company_id, key, value) VALUES (?, 'site_name', ?) "
            "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value",
            (company_id, site_name),
        )
        db.execute(
            "INSERT INTO settings (company_id, key, value) VALUES (?, 'support_email', ?) "
            "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value",
            (company_id, payload.support_email),
        )
        db.execute(
            "INSERT INTO settings (company_id, key, value) VALUES (?, 'auto_assign', ?) "
            "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value",
            (company_id, "1" if payload.auto_assign else "0"),
        )
        if "email_notifications" in provided and payload.email_notifications is not None:
            db.execute(
                "INSERT INTO settings (company_id, key, value) VALUES (?, 'email_notifications', ?) "
                "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value",
                (company_id, "1" if payload.email_notifications else "0"),
            )
        if "allow_client_signup" in provided and payload.allow_client_signup is not None:
            db.execute(
                "INSERT INTO settings (company_id, key, value) VALUES (?, 'allow_client_signup', ?) "
                "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value",
                (company_id, "1" if payload.allow_client_signup else "0"),
            )
        db.execute(
            "UPDATE companies SET name = ? WHERE id = ?",
            (site_name, company_id),
        )
    admin["company_name"] = site_name
    return {"settings": get_settings(admin, db)}


@router.get("/admin/export")
def export_company_data(admin: AdminUser, db: Db) -> Response:
    """Exporta todos los datos de la empresa en JSON (portabilidad LPD/RGPD)."""
    cid = admin["company_id"]
    company = dict(
        db.execute(
            "SELECT id, name, slug, is_active, created_at FROM companies WHERE id = ?", (cid,)
        ).fetchone()
    )
    users = [
        dict(r)
        for r in db.execute(
            "SELECT id, email, name, role, title, is_active, email_verified, created_at, last_login_at "
            "FROM users WHERE company_id = ? ORDER BY id",
            (cid,),
        ).fetchall()
    ]
    categories = [
        dict(r)
        for r in db.execute(
            "SELECT id, name, description, color, sort_order, is_active, created_at "
            "FROM categories WHERE company_id = ? ORDER BY sort_order, id",
            (cid,),
        ).fetchall()
    ]
    sla_policies = [
        dict(r)
        for r in db.execute(
            "SELECT priority, name, first_response_minutes, resolution_minutes, is_active, updated_at "
            "FROM sla_policies WHERE company_id = ? ORDER BY id",
            (cid,),
        ).fetchall()
    ]
    tickets = [
        dict(r)
        for r in db.execute(
            "SELECT * FROM tickets WHERE company_id = ? ORDER BY id", (cid,)
        ).fetchall()
    ]
    comments = [
        dict(r)
        for r in db.execute(
            "SELECT c.* FROM comments c JOIN tickets t ON t.id = c.ticket_id "
            "WHERE t.company_id = ? ORDER BY c.id",
            (cid,),
        ).fetchall()
    ]
    attachments = [
        dict(r)
        for r in db.execute(
            "SELECT a.id, a.ticket_id, a.comment_id, a.filename, a.content_type, a.size, "
            "a.uploaded_by, a.created_at FROM attachments a "
            "JOIN tickets t ON t.id = a.ticket_id WHERE t.company_id = ? ORDER BY a.id",
            (cid,),
        ).fetchall()
    ]
    events = [
        dict(r)
        for r in db.execute(
            "SELECT e.* FROM ticket_events e JOIN tickets t ON t.id = e.ticket_id "
            "WHERE t.company_id = ? ORDER BY e.id",
            (cid,),
        ).fetchall()
    ]
    equipment = [
        dict(r)
        for r in db.execute(
            "SELECT * FROM equipment WHERE company_id = ? ORDER BY id", (cid,)
        ).fetchall()
    ]
    payload = {
        "exported_at": security.now_iso(),
        "company": company,
        "settings": get_settings(admin, db),
        "users": users,
        "categories": categories,
        "sla_policies": sla_policies,
        "equipment": equipment,
        "tickets": tickets,
        "comments": comments,
        "attachments": attachments,
        "events": events,
    }
    slug = company.get("slug") or "empresa"
    return Response(
        content=json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="ticketsfix-{slug}-export.json"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/admin/outbox")
def outbox(admin: AdminUser, db: Db, limit: int = 50) -> dict:
    limit = min(100, max(1, limit))
    rows = db.execute(
        "SELECT * FROM email_outbox WHERE company_id = ? "
        "ORDER BY created_at DESC, id DESC LIMIT ?",
        (admin["company_id"], limit),
    ).fetchall()
    return {"items": [dict(row) for row in rows]}


@router.get("/admin/activity")
def activity(admin: AdminUser, db: Db, limit: int = 40) -> dict:
    limit = min(100, max(1, limit))
    rows = db.execute(
        "SELECT e.id, e.type, e.field, e.old_value, e.new_value, e.meta, e.created_at, "
        "t.id AS ticket_id, t.ref AS ticket_ref, t.subject AS ticket_subject, "
        "u.name AS actor_name, u.avatar_color AS actor_color "
        "FROM ticket_events e JOIN tickets t ON t.id = e.ticket_id "
        "LEFT JOIN users u ON u.id = e.actor_id "
        "WHERE t.company_id = ? "
        "ORDER BY e.created_at DESC, e.id DESC LIMIT ?",
        (admin["company_id"], limit),
    ).fetchall()
    return {"items": [dict(row) for row in rows]}


@router.get("/admin/audit/{ticket_id}")
def ticket_audit(ticket_id: int, admin: AdminUser, db: Db) -> dict:
    owner = db.execute(
        "SELECT id FROM tickets WHERE id = ? AND company_id = ?",
        (ticket_id, admin["company_id"]),
    ).fetchone()
    if owner is None:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    rows = db.execute(
        "SELECT e.*, u.name AS actor_name, u.avatar_color AS actor_color "
        "FROM ticket_events e LEFT JOIN users u ON u.id = e.actor_id "
        "WHERE e.ticket_id = ? ORDER BY e.created_at ASC, e.id ASC",
        (ticket_id,),
    ).fetchall()
    return {"items": [dict(row) for row in rows]}


@router.get("/health")
def health(db: Db) -> dict:
    db.execute("SELECT 1").fetchone()
    return {
        "status": "ok",
        "version": config.VERSION,
        "database": "ok",
        "statuses": ALL_STATUSES,
    }
