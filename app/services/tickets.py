"""Ticket domain logic: queries, lifecycle, SLA targets, comments, attachments."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from datetime import datetime, timedelta

from fastapi import BackgroundTasks, HTTPException

from app import config, i18n
from app.deps import TICKET_SELECT
from app.security import hash_password, iso, new_token, now_iso, utcnow
from app.services import clients as clients_service
from app.services import mailer, tenants
from app.services.activity import add_event, enqueue_email, notify, notify_staff
from app.services.serializers import (
    attachment_item,
    comment_item,
    event_item,
    ticket_summary,
)

ACTIVE_STATUSES = ("open", "in_progress", "waiting")
ALL_STATUSES = ("open", "in_progress", "waiting", "resolved", "closed")
PRIORITIES = ("low", "normal", "high", "urgent")

# Tipos de solicitud del formulario de makotech.ch: etiqueta visible y etiqueta interna.
INTAKE_TYPE_MAP: dict[str, tuple[str, str]] = {
    "service": ("Soporte / Diagnóstico de fallo", "soporte"),
    "service-rca": ("Investigación de causa raíz (RCA)", "rca"),
    "info-audit": ("Consultoría / Auditoría", "consultoria"),
    "info-maint": ("Mantenimiento preventivo", "mantenimiento"),
}

STATUS_TRANSITIONS = {
    "open": {"in_progress", "waiting", "resolved", "closed"},
    "in_progress": {"open", "waiting", "resolved", "closed"},
    "waiting": {"open", "in_progress", "resolved", "closed"},
    "resolved": {"closed", "open"},
    "closed": {"open"},
}

SORT_MAP = {
    "updated": "t.last_activity_at DESC, t.id DESC",
    "created": "t.created_at DESC, t.id DESC",
    "oldest": "t.last_activity_at ASC, t.id ASC",
    "priority": (
        "CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 "
        "WHEN 'normal' THEN 2 ELSE 3 END ASC, t.last_activity_at DESC"
    ),
    "due": (
        "CASE WHEN t.resolution_due_at IS NULL THEN 1 ELSE 0 END ASC, "
        "t.resolution_due_at ASC"
    ),
}


def get_setting(
    conn: sqlite3.Connection,
    key: str,
    default: str | None = None,
    *,
    company_id: int = 0,
) -> str | None:
    row = conn.execute(
        "SELECT value FROM settings WHERE company_id = ? AND key = ?",
        (company_id, key),
    ).fetchone()
    return row["value"] if row else default


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _tag_names(conn: sqlite3.Connection, ticket_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT tg.name FROM ticket_tags tt JOIN tags tg ON tg.id = tt.tag_id "
        "WHERE tt.ticket_id = ? ORDER BY tg.name",
        (ticket_id,),
    ).fetchall()
    return [row["name"] for row in rows]


def set_tags(conn: sqlite3.Connection, ticket_id: int, tags: list[str]) -> list[str]:
    conn.execute("DELETE FROM ticket_tags WHERE ticket_id = ?", (ticket_id,))
    clean: list[str] = []
    for raw in tags:
        name = raw.strip().lower()[:30].strip("-")
        if not name or name in clean:
            continue
        conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        tag = conn.execute(
            "SELECT id FROM tags WHERE name = ? COLLATE NOCASE", (name,)
        ).fetchone()
        if tag:
            conn.execute(
                "INSERT OR IGNORE INTO ticket_tags (ticket_id, tag_id) VALUES (?, ?)",
                (ticket_id, tag["id"]),
            )
            clean.append(name)
    conn.execute(
        "UPDATE tickets SET tags_cache = ? WHERE id = ?",
        (json.dumps(clean, ensure_ascii=False), ticket_id),
    )
    return clean


def _tags_map(conn: sqlite3.Connection, ids: list[int]) -> dict[int, list[str]]:
    if not ids:
        return {}
    placeholders = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT tt.ticket_id, tg.name FROM ticket_tags tt "
        f"JOIN tags tg ON tg.id = tt.tag_id WHERE tt.ticket_id IN ({placeholders}) "
        f"ORDER BY tg.name",
        ids,
    ).fetchall()
    result: dict[int, list[str]] = {}
    for row in rows:
        result.setdefault(row["ticket_id"], []).append(row["name"])
    return result


def _counts_map(
    conn: sqlite3.Connection, ids: list[int], table: str, *, public_only: bool = False
) -> dict[int, int]:
    if not ids:
        return {}
    placeholders = ",".join("?" * len(ids))
    extra = " AND is_internal = 0" if public_only and table == "comments" else ""
    rows = conn.execute(
        f"SELECT ticket_id, COUNT(*) AS n FROM {table} "
        f"WHERE ticket_id IN ({placeholders}){extra} GROUP BY ticket_id",
        ids,
    ).fetchall()
    return {row["ticket_id"]: row["n"] for row in rows}


def _paginate(page: int, per_page: int) -> tuple[int, int, int]:
    page = max(1, page)
    per_page = min(5000, max(5, per_page))
    return page, per_page, (page - 1) * per_page


def list_tickets(
    conn: sqlite3.Connection,
    user: dict,
    *,
    q: str | None = None,
    statuses: list[str] | None = None,
    priorities: list[str] | None = None,
    category_id: int | None = None,
    client_id: int | None = None,
    assignee: str | None = None,
    tag: str | None = None,
    sla: str | None = None,
    sort: str = "updated",
    view: str | None = None,
    page: int = 1,
    per_page: int = 15,
    with_total: bool = True,
) -> dict:
    now = utcnow()
    now_s = iso(now)
    where: list[str] = ["t.company_id = ?"]
    params: list[object] = [user["company_id"]]

    if user["role"] == "requester":
        where.append(
            "(t.requester_id = ? OR t.client_id IN "
            "(SELECT id FROM clients WHERE requester_id = ?))"
        )
        params.extend([user["id"], user["id"]])
    elif view == "mine":
        where.append("t.assignee_id = ?")
        params.append(user["id"])
    elif view == "unassigned":
        where.append("t.assignee_id IS NULL")
        where.append(f"t.status IN ({','.join('?' * len(ACTIVE_STATUSES))})")
        params.extend(ACTIVE_STATUSES)

    if q:
        needle = _like(q.strip())
        where.append(
            "(t.subject LIKE ? ESCAPE '\\' OR t.description LIKE ? ESCAPE '\\' "
            "OR t.ref LIKE ? ESCAPE '\\' OR t.tags_cache LIKE ? ESCAPE '\\' "
            "OR cl.name LIKE ? ESCAPE '\\' OR cl.contact_name LIKE ? ESCAPE '\\' "
            "OR cl.phone LIKE ? ESCAPE '\\' OR cl.email LIKE ? ESCAPE '\\' "
            "OR e.name LIKE ? ESCAPE '\\' OR e.serial_number LIKE ? ESCAPE '\\')"
        )
        params.extend([needle] * 10)

    if statuses:
        valid = [s for s in statuses if s in ALL_STATUSES]
        if valid:
            where.append(f"t.status IN ({','.join('?' * len(valid))})")
            params.extend(valid)

    if priorities:
        valid = [p for p in priorities if p in PRIORITIES]
        if valid:
            where.append(f"t.priority IN ({','.join('?' * len(valid))})")
            params.extend(valid)

    if category_id:
        where.append("t.category_id = ?")
        params.append(category_id)

    if client_id:
        where.append("t.client_id = ?")
        params.append(client_id)

    if assignee:
        if assignee == "me":
            where.append("t.assignee_id = ?")
            params.append(user["id"])
        elif assignee == "unassigned":
            where.append("t.assignee_id IS NULL")
        elif assignee.isdigit():
            where.append("t.assignee_id = ?")
            params.append(int(assignee))

    if tag:
        where.append(
            "EXISTS (SELECT 1 FROM ticket_tags tt JOIN tags tg ON tg.id = tt.tag_id "
            "WHERE tt.ticket_id = t.id AND tg.name = ?)"
        )
        params.append(tag.strip().lower())

    if sla == "breached":
        where.append("t.status NOT IN ('resolved', 'closed')")
        where.append(
            "((t.first_response_at IS NULL AND t.response_due_at IS NOT NULL "
            "AND t.response_due_at < ?) OR (t.resolved_at IS NULL "
            "AND t.resolution_due_at IS NOT NULL AND t.resolution_due_at < ?))"
        )
        params.extend([now_s, now_s])
    elif sla == "at_risk":
        where.append("t.status NOT IN ('resolved', 'closed')")
        where.append(
            "NOT ((t.first_response_at IS NULL AND t.response_due_at IS NOT NULL "
            "AND t.response_due_at < ?) OR (t.resolved_at IS NULL "
            "AND t.resolution_due_at IS NOT NULL AND t.resolution_due_at < ?))"
        )
        where.append(
            "t.resolution_due_at IS NOT NULL AND julianday(t.resolution_due_at) > julianday(?) "
            "AND julianday(?) >= julianday(t.resolution_due_at) - 0.2 * "
            "(julianday(t.resolution_due_at) - julianday(t.created_at))"
        )
        params.extend([now_s, now_s, now_s, now_s])

    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = (
        conn.execute(
            "SELECT COUNT(*) AS n FROM tickets t"
            " LEFT JOIN clients cl ON cl.id = t.client_id"
            " LEFT JOIN equipment e ON e.id = t.equipment_id"
            + clause,
            params,
        ).fetchone()["n"]
        if with_total
        else None
    )

    page, per_page, offset = _paginate(page, per_page)
    order = SORT_MAP.get(sort, SORT_MAP["updated"])
    rows = conn.execute(
        f"{TICKET_SELECT}{clause} ORDER BY {order} LIMIT ? OFFSET ?",
        [*params, per_page, offset],
    ).fetchall()

    ids = [row["id"] for row in rows]
    tags = _tags_map(conn, ids)
    comments = _counts_map(
        conn, ids, "comments", public_only=user["role"] == "requester"
    )
    attachments = _counts_map(conn, ids, "attachments")

    items = [
        ticket_summary(
            dict(row),
            tags=tags.get(row["id"], []),
            comments_count=comments.get(row["id"], 0),
            attachments_count=attachments.get(row["id"], 0),
            now=now,
        )
        for row in rows
    ]
    resolved_total = len(items) if total is None else total
    pages = max(1, (resolved_total + per_page - 1) // per_page)
    return {
        "items": items,
        "total": resolved_total,
        "page": min(page, pages),
        "per_page": per_page,
        "pages": pages,
    }


def get_ticket_detail(conn: sqlite3.Connection, row: sqlite3.Row, user: dict) -> dict:
    now = utcnow()
    data = dict(row)
    ticket_id = data["id"]
    is_staff = user["role"] in ("admin", "agent")
    tags = _tag_names(conn, ticket_id)

    comment_where = "" if is_staff else " AND c.is_internal = 0"
    comments = conn.execute(
        "SELECT c.id, c.body, c.is_internal, c.created_at, c.edited_at, "
        "u.id AS author_id, u.name AS author_name, u.role AS author_role, "
        "u.avatar_color AS author_color "
        "FROM comments c JOIN users u ON u.id = c.author_id "
        f"WHERE c.ticket_id = ?{comment_where} ORDER BY c.created_at ASC, c.id ASC",
        (ticket_id,),
    ).fetchall()

    events = []
    if is_staff:
        events = conn.execute(
            "SELECT e.id, e.type, e.field, e.old_value, e.new_value, e.meta, e.created_at, "
            "u.id AS actor_id, u.name AS actor_name, u.avatar_color AS actor_color "
            "FROM ticket_events e LEFT JOIN users u ON u.id = e.actor_id "
            "WHERE e.ticket_id = ? ORDER BY e.created_at ASC, e.id ASC",
            (ticket_id,),
        ).fetchall()

    attachments = conn.execute(
        "SELECT a.id, a.filename, a.content_type, a.size, a.created_at, a.ticket_id, "
        "a.comment_id, u.id AS uploader_id, u.name AS uploader_name, "
        "u.avatar_color AS uploader_color "
        "FROM attachments a LEFT JOIN users u ON u.id = a.uploaded_by "
        "WHERE a.ticket_id = ? ORDER BY a.created_at ASC, a.id ASC",
        (ticket_id,),
    ).fetchall()

    summary = ticket_summary(
        data,
        tags=tags,
        comments_count=len(comments),
        attachments_count=len(attachments),
        now=now,
    )
    summary["description"] = data["description"]
    summary["comments"] = [comment_item(dict(c)) for c in comments]
    summary["events"] = [event_item(dict(e)) for e in events]
    summary["attachments"] = [attachment_item(dict(a)) for a in attachments]
    return summary


def _policy_for(conn: sqlite3.Connection, company_id: int, priority: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM sla_policies WHERE company_id = ? AND priority = ? AND is_active = 1",
        (company_id, priority),
    ).fetchone()


def _sla_due(
    conn: sqlite3.Connection, company_id: int, priority: str, created: datetime
) -> tuple[str | None, str | None]:
    policy = _policy_for(conn, company_id, priority)
    if not policy:
        return None, None
    response_due = iso(created + timedelta(minutes=policy["first_response_minutes"]))
    resolution_due = iso(created + timedelta(minutes=policy["resolution_minutes"]))
    return response_due, resolution_due


def _validate_category(
    conn: sqlite3.Connection, company_id: int, category_id: int | None
) -> None:
    if category_id is None:
        return
    row = conn.execute(
        "SELECT id FROM categories WHERE id = ? AND company_id = ? AND is_active = 1",
        (category_id, company_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Categoría no válida")


def _validate_client(
    conn: sqlite3.Connection, company_id: int, client_id: int | None
) -> int | None:
    if client_id is None:
        return None
    row = conn.execute(
        "SELECT id FROM clients WHERE id = ? AND company_id = ?",
        (client_id, company_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Cliente no válido")
    return int(row["id"])


def _equipment_row(
    conn: sqlite3.Connection, company_id: int, equipment_id: int | None
) -> sqlite3.Row | None:
    if equipment_id is None:
        return None
    row = conn.execute(
        "SELECT id, client_id FROM equipment WHERE id = ? AND company_id = ?",
        (equipment_id, company_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Equipo no válido")
    return row


def _resolve_client_equipment(
    conn: sqlite3.Connection,
    company_id: int,
    client_id: int | None,
    equipment_id: int | None,
) -> tuple[int | None, int | None]:
    """Valida que el equipo pertenezca al cliente indicado y deduce el cliente.

    Si llega un equipo sin cliente, se adopta el dueño del equipo. Si el cliente
    y el equipo no coinciden, se rechaza con 400 para no cruzar datos.
    """
    equipment = _equipment_row(conn, company_id, equipment_id)
    if equipment is not None and equipment["client_id"] is not None:
        owner = int(equipment["client_id"])
        if client_id is not None and int(client_id) != owner:
            raise HTTPException(
                status_code=400,
                detail="El equipo no pertenece al cliente seleccionado",
            )
        client_id = owner
    client_id = _validate_client(conn, company_id, client_id)
    return client_id, equipment_id


def _validate_assignee(
    conn: sqlite3.Connection, company_id: int, assignee_id: int | None
) -> None:
    if assignee_id is None:
        return
    row = conn.execute(
        "SELECT id FROM users WHERE id = ? AND company_id = ? "
        "AND role IN ('admin', 'agent') AND is_active = 1",
        (assignee_id, company_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="El responsable debe ser un agente activo")


def pick_assignee(conn: sqlite3.Connection, company_id: int) -> int | None:
    row = conn.execute(
        "SELECT u.id, COUNT(t.id) AS load FROM users u "
        "LEFT JOIN tickets t ON t.assignee_id = u.id AND t.company_id = u.company_id "
        f"AND t.status IN ({','.join('?' * len(ACTIVE_STATUSES))}) "
        "WHERE u.company_id = ? AND u.role IN ('admin', 'agent') AND u.is_active = 1 "
        "GROUP BY u.id ORDER BY load ASC, u.id ASC LIMIT 1",
        [*ACTIVE_STATUSES, company_id],
    ).fetchone()
    return row["id"] if row else None


def _schedule_mails(bg: BackgroundTasks | None, outbox_ids: list[int]) -> None:
    if bg is None or not outbox_ids or not mailer.smtp_configured():
        return
    for oid in outbox_ids:
        if oid:
            bg.add_task(mailer.deliver_outbox, oid)


def _emails_enabled(conn: sqlite3.Connection, company_id: int) -> bool:
    return get_setting(conn, "email_notifications", "1", company_id=company_id) == "1"


def _csv_safe(value: object) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def export_tickets_csv(
    conn: sqlite3.Connection,
    user: dict,
    *,
    lang: str = "es",
    **filters,
) -> str:
    """Exporta hasta 5000 tickets filtrados de la empresa en CSV compatible con Excel."""
    data = list_tickets(conn, user, page=1, per_page=5000, **filters)
    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM para acentos en Excel
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Ref",
            "Subject",
            "Status",
            "Priority",
            "Category",
            "Requester",
            "Requester Email",
            "Assignee",
            "Tags",
            "Source",
            "SLA",
            "Created At",
            "Last Activity",
        ]
    )
    for item in data["items"]:
        writer.writerow(
            [
                _csv_safe(item["ref"]),
                _csv_safe(item["subject"]),
                _csv_safe(i18n.status_label(lang, item["status"])),
                _csv_safe(item["priority"]),
                _csv_safe(item["category"]["name"] if item.get("category") else ""),
                _csv_safe(item["requester"]["name"] if item.get("requester") else ""),
                _csv_safe(item["requester"]["email"] if item.get("requester") else ""),
                _csv_safe(item["assignee"]["name"] if item.get("assignee") else ""),
                _csv_safe(", ".join(item.get("tags") or [])),
                _csv_safe(item["source"]),
                _csv_safe(item["sla"]["overall"] if item.get("sla") else ""),
                _csv_safe(item["created_at"]),
                _csv_safe(item["last_activity_at"]),
            ]
        )
    return buf.getvalue()


def create_ticket(
    conn: sqlite3.Connection,
    actor: dict,
    data,
    *,
    lang: str = "es",
    bg: BackgroundTasks | None = None,
) -> dict:
    now = utcnow()
    now_s = iso(now)
    company_id = actor["company_id"]
    company_name = actor.get("company_name") or config.APP_NAME
    assignee_id = data.assignee_id
    if assignee_id is not None and actor["role"] == "requester":
        raise HTTPException(status_code=403, detail="No puedes asignar responsables")
    _validate_category(conn, company_id, data.category_id)
    if actor["role"] == "requester":
        # El portal crea automáticamente la ficha de cliente del usuario y solo
        # le permite usar equipos que ya sean suyos.
        own_client = clients_service.find_or_create_for_user(conn, actor)
        client_id = int(own_client["id"])
        if data.client_id is not None and int(data.client_id) != client_id:
            raise HTTPException(status_code=403, detail="No puedes usar otro cliente")
        equipment = _equipment_row(conn, company_id, data.equipment_id)
        if equipment is not None and equipment["client_id"] not in (None, client_id):
            raise HTTPException(status_code=403, detail="Ese equipo no es tuyo")
    else:
        client_id, _ = _resolve_client_equipment(
            conn, company_id, data.client_id, data.equipment_id
        )
    _validate_assignee(conn, company_id, assignee_id)
    if assignee_id is None and get_setting(conn, "auto_assign", company_id=company_id) == "1":
        assignee_id = pick_assignee(conn, company_id)

    response_due, resolution_due = _sla_due(conn, company_id, data.priority, now)
    send_mails = _emails_enabled(conn, company_id)
    outbox_ids: list[int] = []

    with conn:
        ref = tenants.next_ticket_ref(conn, company_id)
        cur = conn.execute(
            "INSERT INTO tickets (company_id, ref, subject, description, status, priority, "
            "source, category_id, client_id, equipment_id, requester_id, assignee_id, "
            "created_at, updated_at, last_activity_at, response_due_at, resolution_due_at, "
            "tags_cache) "
            "VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]')",
            (
                company_id,
                ref,
                data.subject,
                data.description,
                data.priority,
                data.source,
                data.category_id,
                client_id,
                data.equipment_id,
                actor["id"],
                assignee_id,
                now_s,
                now_s,
                now_s,
                response_due,
                resolution_due,
            ),
        )
        ticket_id = int(cur.lastrowid)
        tags = set_tags(conn, ticket_id, data.tags)
        add_event(
            conn,
            ticket_id,
            actor["id"],
            "created",
            meta={"ref": ref, "subject": data.subject, "tags": tags},
        )
        notify_staff(
            conn,
            company_id,
            ticket_id,
            i18n.tr(lang, "notif_ticket_created", ref=ref, subject=data.subject),
            actor_id=actor["id"],
        )
        if send_mails:
            oid = enqueue_email(
                conn,
                actor["email"],
                i18n.tr(lang, "mail_ticket_created_subj", ref=ref),
                i18n.tr(
                    lang,
                    "mail_ticket_created_body",
                    name=actor["name"],
                    ref=ref,
                    subject=data.subject,
                    url=config.PUBLIC_URL,
                    ticket_id=ticket_id,
                    company=company_name,
                ),
                company_id=company_id,
            )
            if oid:
                outbox_ids.append(oid)
        if assignee_id:
            assigned = conn.execute(
                "SELECT name, email FROM users WHERE id = ?", (assignee_id,)
            ).fetchone()
            notify(
                conn,
                assignee_id,
                ticket_id,
                "assigned",
                i18n.tr(lang, "notif_ticket_assigned", ref=ref, subject=data.subject),
                actor_id=actor["id"],
            )
            if send_mails and assigned:
                oid = enqueue_email(
                    conn,
                    assigned["email"],
                    i18n.tr(lang, "mail_ticket_assigned_subj", ref=ref),
                    i18n.tr(
                        lang,
                        "mail_ticket_assigned_body",
                        name=assigned["name"],
                        ref=ref,
                        subject=data.subject,
                        url=config.PUBLIC_URL,
                        ticket_id=ticket_id,
                        app=config.APP_NAME,
                    ),
                    company_id=company_id,
                )
                if oid:
                    outbox_ids.append(oid)

    _schedule_mails(bg, outbox_ids)
    row = conn.execute(TICKET_SELECT + " WHERE t.id = ?", (ticket_id,)).fetchone()
    return get_ticket_detail(conn, row, actor)


def _resolve_intake_company(conn: sqlite3.Connection) -> sqlite3.Row:
    if config.INTAKE_COMPANY_ID:
        row = conn.execute(
            "SELECT id, name FROM companies WHERE id = ? AND is_active = 1",
            (config.INTAKE_COMPANY_ID,),
        ).fetchone()
    elif config.INTAKE_COMPANY_SLUG:
        row = conn.execute(
            "SELECT id, name FROM companies WHERE slug = ? AND is_active = 1",
            (config.INTAKE_COMPANY_SLUG,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT id, name FROM companies WHERE is_active = 1 ORDER BY id LIMIT 1"
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=503, detail="Empresa de intake no disponible")
    return row


def _ensure_intake_requester(conn: sqlite3.Connection, company_id: int) -> int:
    """Usuario técnico (sin acceso interactivo) que figura como solicitante del formulario."""
    email = config.INTAKE_ACTOR_EMAIL
    if not email or "@" not in email:
        raise HTTPException(status_code=503, detail="Usuario de intake mal configurado")
    row = conn.execute(
        "SELECT id, company_id, is_active FROM users WHERE email = ?", (email,)
    ).fetchone()
    if row is not None:
        if int(row["company_id"]) != company_id:
            raise HTTPException(
                status_code=503, detail="Usuario de intake asignado a otra empresa"
            )
        if not row["is_active"]:
            with conn:
                conn.execute("UPDATE users SET is_active = 1 WHERE id = ?", (row["id"],))
        return int(row["id"])

    now_s = now_iso()
    # Contraseña aleatoria que se descarta: la cuenta es solo un marcador interno.
    password_hash = hash_password(new_token())
    with conn:
        cur = conn.execute(
            "INSERT INTO users (company_id, email, name, password_hash, role, title, "
            "avatar_color, is_active, is_superadmin, email_verified, created_at) "
            "VALUES (?, ?, ?, ?, 'requester', ?, '#f59e0b', 1, 0, 1, ?)",
            (
                company_id,
                email,
                config.INTAKE_ACTOR_NAME or "Formulario web",
                password_hash,
                "Intake · makotech.ch",
                now_s,
            ),
        )
    return int(cur.lastrowid)


def _find_or_create_intake_client(
    conn: sqlite3.Connection, company_id: int, name: str, email: str
) -> int:
    row = conn.execute(
        "SELECT id FROM clients WHERE company_id = ? AND email IS NOT NULL "
        "AND lower(email) = lower(?) ORDER BY id LIMIT 1",
        (company_id, email),
    ).fetchone()
    if row is not None:
        return int(row["id"])
    now_s = now_iso()
    with conn:
        cur = conn.execute(
            "INSERT INTO clients (company_id, name, contact_name, email, notes, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                company_id,
                name,
                name,
                email,
                "Alta automática desde el formulario web de makotech.ch",
                now_s,
                now_s,
            ),
        )
    return int(cur.lastrowid)


def create_intake_ticket(
    conn: sqlite3.Connection,
    data,
    *,
    bg: BackgroundTasks | None = None,
) -> dict:
    """Crea un ticket real a partir del formulario público de makotech.ch.

    El remitente queda como ficha de cliente (sin cuenta de portal) y un usuario
    técnico interno actúa como solicitante para no exponer cuentas ni sesiones.
    """
    company = _resolve_intake_company(conn)
    company_id = int(company["id"])
    company_name = str(company["name"] or config.APP_NAME)
    name = data.name.strip()
    email = data.email.strip().lower()
    platform = data.platform.strip()
    details = data.details.strip()
    lang = i18n.pick_lang(explicit=data.lang)
    type_label, type_tag = INTAKE_TYPE_MAP.get(data.type, INTAKE_TYPE_MAP["service"])

    subject = f"[makotech.ch] [{platform}] {type_label} — {name}"[:200]
    now = utcnow()
    now_s = iso(now)
    description = "\n".join(
        [
            "--- MAKOTECH TECHNICAL BRIEF ---",
            f"Contacto: {name} <{email}>",
            f"Entorno: {platform}",
            f"Tipo: {type_label} ({data.type})",
            f"Idioma web: {lang.upper()}",
            "Origen: formulario de contacto de makotech.ch",
            f"Fecha: {now_s}",
            "",
            "Detalles:",
            details,
        ]
    )
    if len(description) > 20000:
        description = description[:20000]

    client_id = _find_or_create_intake_client(conn, company_id, name, email)
    requester_id = _ensure_intake_requester(conn, company_id)
    assignee_id = (
        pick_assignee(conn, company_id)
        if get_setting(conn, "auto_assign", "0", company_id=company_id) == "1"
        else None
    )
    response_due, resolution_due = _sla_due(conn, company_id, "normal", now)
    send_mails = _emails_enabled(conn, company_id)
    outbox_ids: list[int] = []
    tags = ["makotech.ch", "formulario-web", type_tag, platform]

    with conn:
        ref = tenants.next_ticket_ref(conn, company_id)
        cur = conn.execute(
            "INSERT INTO tickets (company_id, ref, subject, description, status, priority, "
            "source, category_id, client_id, equipment_id, requester_id, assignee_id, "
            "created_at, updated_at, last_activity_at, response_due_at, resolution_due_at, "
            "tags_cache) "
            "VALUES (?, ?, ?, ?, 'open', 'normal', 'web', NULL, ?, NULL, ?, ?, ?, ?, ?, ?, ?, '[]')",
            (
                company_id,
                ref,
                subject,
                description,
                client_id,
                requester_id,
                assignee_id,
                now_s,
                now_s,
                now_s,
                response_due,
                resolution_due,
            ),
        )
        ticket_id = int(cur.lastrowid)
        clean_tags = set_tags(conn, ticket_id, tags)
        add_event(
            conn,
            ticket_id,
            requester_id,
            "created",
            meta={
                "ref": ref,
                "subject": subject,
                "tags": clean_tags,
                "intake": "makotech.ch",
            },
        )
        notify_staff(
            conn,
            company_id,
            ticket_id,
            i18n.tr("es", "notif_ticket_created", ref=ref, subject=subject),
            actor_id=requester_id,
        )
        if send_mails:
            oid = enqueue_email(
                conn,
                email,
                i18n.tr(lang, "mail_intake_subj", ref=ref),
                i18n.tr(
                    lang,
                    "mail_intake_body",
                    name=name,
                    ref=ref,
                    subject=subject,
                    company=company_name,
                ),
                company_id=company_id,
            )
            if oid:
                outbox_ids.append(oid)

    _schedule_mails(bg, outbox_ids)
    return {"id": ticket_id, "ref": ref, "client_id": client_id, "company_id": company_id}


def update_ticket(
    conn: sqlite3.Connection,
    actor: dict,
    row: sqlite3.Row,
    data,
    *,
    lang: str = "es",
    bg: BackgroundTasks | None = None,
) -> dict:
    current = dict(row)
    ticket_id = current["id"]
    company_id = current["company_id"]
    ref = current["ref"]
    now = utcnow()
    now_s = iso(now)
    is_staff = actor["role"] in ("admin", "agent")
    provided = data.model_fields_set

    allowed_requester_fields = {"subject", "description", "status"}
    if not is_staff:
        forbidden = provided - allowed_requester_fields
        if forbidden:
            raise HTTPException(
                status_code=403,
                detail="Solo el equipo de soporte puede cambiar esos campos",
            )
        if "status" in provided and data.status not in (None, "open"):
            raise HTTPException(
                status_code=403, detail="Solo puedes reabrir un ticket resuelto"
            )
        if current["status"] == "closed" and "subject" in provided:
            raise HTTPException(status_code=403, detail="Un ticket cerrado no se puede editar")

    _validate_category(
        conn, company_id, data.category_id if "category_id" in provided else None
    )
    pair_changed: tuple[int | None, int | None] | None = None
    if {"client_id", "equipment_id"} & provided:
        target_client = data.client_id if "client_id" in provided else current["client_id"]
        target_equipment = (
            data.equipment_id if "equipment_id" in provided else current["equipment_id"]
        )
        pair_changed = _resolve_client_equipment(
            conn, company_id, target_client, target_equipment
        )
    if "assignee_id" in provided:
        _validate_assignee(conn, company_id, data.assignee_id)

    new_status = data.status if "status" in provided else None
    if new_status and new_status != current["status"]:
        if new_status not in STATUS_TRANSITIONS.get(current["status"], set()):
            raise HTTPException(
                status_code=400,
                detail=f"Transición no permitida: {current['status']} → {new_status}",
            )

    updates: list[str] = []
    params: list[object] = []
    changes: list[tuple[str, object, object]] = []

    def change(field: str, old: object, new: object) -> None:
        if new == old:
            return
        updates.append(f"{field} = ?")
        params.append(new)
        changes.append((field, old, new))

    if "subject" in provided:
        change("subject", current["subject"], data.subject)
    if "description" in provided:
        change("description", current["description"], data.description)
    if "source" in provided:
        change("source", current["source"], data.source)
    if "priority" in provided:
        change("priority", current["priority"], data.priority)
        if data.priority != current["priority"]:
            created = current["created_at"]
            from app.security import parse_iso

            created_dt = parse_iso(created) or now
            response_due, resolution_due = _sla_due(conn, company_id, data.priority, created_dt)
            updates.extend(["response_due_at = ?", "resolution_due_at = ?"])
            params.extend([response_due, resolution_due])
    if "category_id" in provided:
        change("category_id", current["category_id"], data.category_id)
    if pair_changed is not None:
        client_id, equipment_id = pair_changed
        change("client_id", current["client_id"], client_id)
        change("equipment_id", current["equipment_id"], equipment_id)
    if "assignee_id" in provided:
        change("assignee_id", current["assignee_id"], data.assignee_id)
    tag_old: list[str] = []
    tag_new: list[str] | None = None
    if "tags" in provided and data.tags is not None:
        tag_old = _tag_names(conn, ticket_id)
        tag_new = sorted({t.strip().lower()[:30].strip("-") for t in data.tags if t.strip()})
        tag_new = [t for t in tag_new if t][:10]

    def apply_tags() -> None:
        # Los tags se aplican SIEMPRE dentro de una transacción (ver rama "sin updates").
        if tag_new is None:
            return
        set_tags(conn, ticket_id, tag_new)
        for tag in sorted(set(tag_new) - set(tag_old)):
            add_event(conn, ticket_id, actor["id"], "tag_added", field="tags", new_value=tag)
        for tag in sorted(set(tag_old) - set(tag_new)):
            add_event(conn, ticket_id, actor["id"], "tag_removed", field="tags", old_value=tag)

    first_response = current["first_response_at"]
    if new_status and new_status != current["status"]:
        change("status", current["status"], new_status)
        if new_status == "resolved":
            updates.append("resolved_at = ?")
            params.append(now_s)
            if not first_response:
                updates.append("first_response_at = ?")
                params.append(now_s)
                first_response = now_s
        elif new_status == "closed":
            updates.append("closed_at = ?")
            params.append(now_s)
            updates.append("resolved_at = COALESCE(resolved_at, ?)")
            params.append(now_s)
            if not first_response:
                updates.append("first_response_at = ?")
                params.append(now_s)
                first_response = now_s
        elif new_status in ACTIVE_STATUSES:
            updates.extend(["resolved_at = NULL", "closed_at = NULL"])

    if not updates:
        # PATCH sin campos de ticket (p.ej. solo tags): aún así hay que commitear.
        if tag_new is not None:
            with conn:
                apply_tags()
                conn.execute(
                    "UPDATE tickets SET updated_at = ?, last_activity_at = ? WHERE id = ?",
                    (now_s, now_s, ticket_id),
                )
        return get_ticket_detail(conn, row, actor)

    updates.extend(["updated_at = ?", "last_activity_at = ?"])
    params.extend([now_s, now_s])
    params.append(ticket_id)

    send_mails = _emails_enabled(conn, company_id)
    company_name = actor.get("company_name") or config.APP_NAME
    outbox_ids: list[int] = []

    with conn:
        conn.execute(f"UPDATE tickets SET {', '.join(updates)} WHERE id = ?", params)
        apply_tags()
        for field, old, new in changes:
            if field == "status":
                add_event(
                    conn, ticket_id, actor["id"], "status_changed",
                    field="status", old_value=old, new_value=new,
                )
            elif field == "priority":
                add_event(
                    conn, ticket_id, actor["id"], "priority_changed",
                    field="priority", old_value=old, new_value=new,
                )
            elif field == "assignee_id":
                old_name = (
                    conn.execute("SELECT name FROM users WHERE id = ?", (old,)).fetchone()["name"]
                    if old
                    else None
                )
                new_name = (
                    conn.execute("SELECT name FROM users WHERE id = ?", (new,)).fetchone()["name"]
                    if new
                    else None
                )
                add_event(
                    conn, ticket_id, actor["id"], "assignee_changed",
                    field="assignee_id", old_value=old_name, new_value=new_name,
                )
            elif field == "category_id":
                old_name = (
                    conn.execute("SELECT name FROM categories WHERE id = ?", (old,)).fetchone()["name"]
                    if old
                    else None
                )
                new_name = (
                    conn.execute("SELECT name FROM categories WHERE id = ?", (new,)).fetchone()["name"]
                    if new
                    else None
                )
                add_event(
                    conn, ticket_id, actor["id"], "category_changed",
                    field="category_id", old_value=old_name, new_value=new_name,
                )
            elif field in ("client_id", "equipment_id"):
                table = "clients" if field == "client_id" else "equipment"
                old_name = (
                    conn.execute(f"SELECT name FROM {table} WHERE id = ?", (old,)).fetchone()["name"]
                    if old
                    else None
                )
                new_name = (
                    conn.execute(f"SELECT name FROM {table} WHERE id = ?", (new,)).fetchone()["name"]
                    if new
                    else None
                )
                add_event(
                    conn, ticket_id, actor["id"],
                    "client_changed" if field == "client_id" else "equipment_changed",
                    field=field, old_value=old_name, new_value=new_name,
                )
            else:
                add_event(
                    conn, ticket_id, actor["id"], "updated",
                    field=field, old_value=old, new_value=new,
                )

        if "assignee_id" in provided and data.assignee_id and data.assignee_id != current["assignee_id"]:
            assignee = conn.execute(
                "SELECT name, email FROM users WHERE id = ?", (data.assignee_id,)
            ).fetchone()
            notify(
                conn,
                data.assignee_id,
                ticket_id,
                "assigned",
                i18n.tr(lang, "notif_ticket_assigned", ref=ref, subject=current["subject"]),
                actor_id=actor["id"],
            )
            if send_mails and assignee:
                oid = enqueue_email(
                    conn,
                    assignee["email"],
                    i18n.tr(lang, "mail_ticket_assigned_subj", ref=ref),
                    i18n.tr(
                        lang,
                        "mail_ticket_assigned_body",
                        name=assignee["name"],
                        ref=ref,
                        subject=current["subject"],
                        url=config.PUBLIC_URL,
                        ticket_id=ticket_id,
                        app=config.APP_NAME,
                    ),
                    company_id=company_id,
                )
                if oid:
                    outbox_ids.append(oid)

        if new_status and new_status != current["status"]:
            requester = conn.execute(
                "SELECT name, email FROM users WHERE id = ?", (current["requester_id"],)
            ).fetchone()
            status_text = i18n.status_label(lang, new_status)
            notify(
                conn,
                current["requester_id"],
                ticket_id,
                "status_changed",
                i18n.tr(lang, "notif_ticket_status", ref=ref, status=status_text),
                actor_id=actor["id"],
            )
            if send_mails and requester:
                oid = enqueue_email(
                    conn,
                    requester["email"],
                    i18n.tr(lang, "mail_ticket_status_subj", ref=ref, status=status_text),
                    i18n.tr(
                        lang,
                        "mail_ticket_status_body",
                        name=requester["name"],
                        ref=ref,
                        subject=current["subject"],
                        status=status_text,
                        url=config.PUBLIC_URL,
                        ticket_id=ticket_id,
                        company=company_name,
                    ),
                    company_id=company_id,
                )
                if oid:
                    outbox_ids.append(oid)

    _schedule_mails(bg, outbox_ids)
    fresh = conn.execute(TICKET_SELECT + " WHERE t.id = ?", (ticket_id,)).fetchone()
    return get_ticket_detail(conn, fresh, actor)


def add_comment(
    conn: sqlite3.Connection,
    actor: dict,
    row: sqlite3.Row,
    data,
    *,
    lang: str = "es",
    bg: BackgroundTasks | None = None,
) -> dict:
    current = dict(row)
    ticket_id = current["id"]
    company_id = current["company_id"]
    company_name = actor.get("company_name") or config.APP_NAME
    ref = current["ref"]
    is_staff = actor["role"] in ("admin", "agent")
    if data.is_internal and not is_staff:
        raise HTTPException(status_code=403, detail="Solo el equipo puede dejar notas internas")

    now = utcnow()
    now_s = iso(now)
    send_mails = _emails_enabled(conn, company_id)
    outbox_ids: list[int] = []
    with conn:
        cur = conn.execute(
            "INSERT INTO comments (ticket_id, author_id, body, is_internal, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (ticket_id, actor["id"], data.body, 1 if data.is_internal else 0, now_s),
        )
        comment_id = cur.lastrowid
        if is_staff and not data.is_internal and not current["first_response_at"]:
            conn.execute(
                "UPDATE tickets SET first_response_at = ? WHERE id = ?", (now_s, ticket_id)
            )
        conn.execute(
            "UPDATE tickets SET updated_at = ?, last_activity_at = ? WHERE id = ?",
            (now_s, now_s, ticket_id),
        )
        add_event(
            conn,
            ticket_id,
            actor["id"],
            "comment_added",
            meta={"comment_id": comment_id, "internal": data.is_internal},
        )

        requester = conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (current["requester_id"],)
        ).fetchone()
        assignee = None
        if current["assignee_id"]:
            assignee = conn.execute(
                "SELECT id, name, email FROM users WHERE id = ?", (current["assignee_id"],)
            ).fetchone()

        if is_staff:
            if data.is_internal:
                if assignee:
                    notify(
                        conn, assignee["id"], ticket_id, "internal_note",
                        i18n.tr(lang, "notif_ticket_internal", ref=ref), actor_id=actor["id"],
                    )
            elif current["requester_id"] != actor["id"]:
                notify(
                    conn,
                    current["requester_id"],
                    ticket_id,
                    "reply",
                    i18n.tr(lang, "notif_ticket_reply", ref=ref),
                    actor_id=actor["id"],
                )
                if send_mails and requester:
                    oid = enqueue_email(
                        conn,
                        requester["email"],
                        i18n.tr(lang, "mail_ticket_reply_subj", ref=ref),
                        i18n.tr(
                            lang,
                            "mail_ticket_reply_body",
                            name=requester["name"],
                            ref=ref,
                            subject=current["subject"],
                            url=config.PUBLIC_URL,
                            ticket_id=ticket_id,
                            company=company_name,
                        ),
                        company_id=company_id,
                    )
                    if oid:
                        outbox_ids.append(oid)
        else:
            targets = [assignee] if assignee else conn.execute(
                "SELECT id, name, email FROM users WHERE company_id = ? "
                "AND role IN ('admin', 'agent') AND is_active = 1",
                (company_id,),
            ).fetchall()
            for target in targets:
                notify(
                    conn,
                    target["id"],
                    ticket_id,
                    "requester_reply",
                    i18n.tr(lang, "notif_ticket_req_reply", actor=actor["name"], ref=ref),
                    actor_id=actor["id"],
                )
                if send_mails and target["id"] != actor["id"]:
                    oid = enqueue_email(
                        conn,
                        target["email"],
                        i18n.tr(lang, "mail_ticket_reply_subj", ref=ref),
                        i18n.tr(
                            lang,
                            "mail_ticket_reply_body",
                            name=target["name"],
                            ref=ref,
                            subject=current["subject"],
                            url=config.PUBLIC_URL,
                            ticket_id=ticket_id,
                            company=company_name,
                        ),
                        company_id=company_id,
                    )
                    if oid:
                        outbox_ids.append(oid)

    _schedule_mails(bg, outbox_ids)
    fresh = conn.execute(TICKET_SELECT + " WHERE t.id = ?", (ticket_id,)).fetchone()
    return get_ticket_detail(conn, fresh, actor)


def register_attachment(
    conn: sqlite3.Connection,
    actor: dict,
    row: sqlite3.Row,
    *,
    filename: str,
    stored_name: str,
    content_type: str,
    size: int,
    comment_id: int | None = None,
) -> dict:
    ticket_id = row["id"]
    now_s = now_iso()
    with conn:
        conn.execute(
            "INSERT INTO attachments (ticket_id, comment_id, filename, stored_name, "
            "content_type, size, uploaded_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ticket_id, comment_id, filename, stored_name, content_type, size, actor["id"], now_s),
        )
        conn.execute(
            "UPDATE tickets SET updated_at = ?, last_activity_at = ? WHERE id = ?",
            (now_s, now_s, ticket_id),
        )
        add_event(
            conn,
            ticket_id,
            actor["id"],
            "attachment_added",
            meta={"filename": filename, "size": size},
        )
    fresh = conn.execute(TICKET_SELECT + " WHERE t.id = ?", (ticket_id,)).fetchone()
    return get_ticket_detail(conn, fresh, actor)


def bulk_update(
    conn: sqlite3.Connection,
    actor: dict,
    payload,
    *,
    lang: str = "es",
    bg: BackgroundTasks | None = None,
) -> dict:
    if actor["role"] not in ("admin", "agent"):
        raise HTTPException(status_code=403, detail="Necesitas permisos de agente")
    updated = 0
    errors: list[str] = []
    for ticket_id in payload.ids:
        try:
            row = conn.execute(
                TICKET_SELECT + " WHERE t.id = ? AND t.company_id = ?",
                (ticket_id, actor["company_id"]),
            ).fetchone()
            if not row:
                errors.append(f"Ticket {ticket_id} no encontrado")
                continue
            from app.models import TicketUpdateIn

            if payload.action == "assign_me":
                data = TicketUpdateIn(assignee_id=actor["id"])
            elif payload.action == "unassign":
                data = TicketUpdateIn(assignee_id=None)
            elif payload.action == "status":
                if payload.value not in ALL_STATUSES:
                    raise HTTPException(status_code=400, detail="Estado no válido")
                data = TicketUpdateIn(status=payload.value)
            elif payload.action == "priority":
                if payload.value not in PRIORITIES:
                    raise HTTPException(status_code=400, detail="Prioridad no válida")
                data = TicketUpdateIn(priority=payload.value)
            else:
                raise HTTPException(status_code=400, detail="Acción no válida")
            update_ticket(conn, actor, row, data, lang=lang, bg=bg)
            updated += 1
        except HTTPException as exc:
            errors.append(f"{ticket_id}: {exc.detail}")
    return {"updated": updated, "errors": errors}
