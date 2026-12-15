"""Ticket endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, Response

from app import config, i18n
from app.deps import CurrentUser, Db, load_ticket
from app.models import CommentCreateIn, TicketBulkIn, TicketCreateIn, TicketUpdateIn
from app.security import utcnow
from app.services import tickets as ticket_service

router = APIRouter(prefix="/api", tags=["tickets"])


def _split(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [part.strip() for part in value.split(",") if part.strip()]


@router.get("/tickets")
def list_tickets(
    user: CurrentUser,
    db: Db,
    q: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    category_id: int | None = None,
    client_id: int | None = None,
    assignee: str | None = None,
    tag: str | None = None,
    sla: str | None = None,
    sort: str = "updated",
    view: str | None = None,
    page: int = 1,
    per_page: int = 15,
) -> dict:
    return ticket_service.list_tickets(
        db,
        user,
        q=q,
        statuses=_split(status_filter),
        priorities=_split(priority),
        category_id=category_id,
        client_id=client_id,
        assignee=assignee,
        tag=tag,
        sla=sla,
        sort=sort,
        view=view,
        page=page,
        per_page=per_page,
    )


@router.get("/tickets/export.csv")
def export_tickets_csv(
    request: Request,
    user: CurrentUser,
    db: Db,
    q: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    category_id: int | None = None,
    assignee: str | None = None,
    tag: str | None = None,
    sla: str | None = None,
    sort: str = "updated",
    view: str | None = None,
) -> Response:
    lang = i18n.request_lang(request)
    csv_text = ticket_service.export_tickets_csv(
        db,
        user,
        lang=lang,
        q=q,
        statuses=_split(status_filter),
        priorities=_split(priority),
        category_id=category_id,
        assignee=assignee,
        tag=tag,
        sla=sla,
        sort=sort,
        view=view,
    )
    slug = user.get("company_slug") or "tickets"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="tickets-{slug}.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/tickets", status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreateIn,
    request: Request,
    bg: BackgroundTasks,
    user: CurrentUser,
    db: Db,
) -> dict:
    return ticket_service.create_ticket(
        db, user, payload, lang=i18n.request_lang(request), bg=bg
    )


@router.post("/tickets/bulk")
def bulk_update(
    payload: TicketBulkIn,
    request: Request,
    bg: BackgroundTasks,
    user: CurrentUser,
    db: Db,
) -> dict:
    if user["role"] not in ("admin", "agent"):
        raise HTTPException(status_code=403, detail="Necesitas permisos de agente")
    return ticket_service.bulk_update(
        db, user, payload, lang=i18n.request_lang(request), bg=bg
    )


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user: CurrentUser, db: Db) -> dict:
    row = load_ticket(db, ticket_id, user)
    return ticket_service.get_ticket_detail(db, row, user)


@router.patch("/tickets/{ticket_id}")
def update_ticket(
    ticket_id: int,
    payload: TicketUpdateIn,
    request: Request,
    bg: BackgroundTasks,
    user: CurrentUser,
    db: Db,
) -> dict:
    row = load_ticket(db, ticket_id, user)
    return ticket_service.update_ticket(
        db, user, row, payload, lang=i18n.request_lang(request), bg=bg
    )


@router.post("/tickets/{ticket_id}/comments", status_code=status.HTTP_201_CREATED)
def add_comment(
    ticket_id: int,
    payload: CommentCreateIn,
    request: Request,
    bg: BackgroundTasks,
    user: CurrentUser,
    db: Db,
) -> dict:
    row = load_ticket(db, ticket_id, user)
    return ticket_service.add_comment(
        db, user, row, payload, lang=i18n.request_lang(request), bg=bg
    )


@router.post("/tickets/{ticket_id}/attachments", status_code=status.HTTP_201_CREATED)
def upload_attachments(
    ticket_id: int,
    user: CurrentUser,
    db: Db,
    files: list[UploadFile] = File(...),
) -> dict:
    row = load_ticket(db, ticket_id, user)
    if not files:
        raise HTTPException(status_code=400, detail="No se ha enviado ningún archivo")
    if len(files) > config.MAX_ATTACHMENTS_PER_UPLOAD:
        raise HTTPException(
            status_code=400,
            detail=f"Máximo {config.MAX_ATTACHMENTS_PER_UPLOAD} archivos por envío",
        )

    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    detail: dict | None = None
    for upload in files:
        original = Path(upload.filename or "archivo").name.strip() or "archivo"
        original = "".join(ch for ch in original if ch.isprintable())[:200]
        suffix = Path(original).suffix.lower()
        if suffix not in config.ALLOWED_UPLOAD_SUFFIXES:
            raise HTTPException(
                status_code=400,
                detail=f"Tipo de archivo no permitido: {original}",
            )
        data = upload.file.read(config.MAX_UPLOAD_BYTES + 1)
        if len(data) > config.MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"{original} supera el límite de 10 MB",
            )
        if not data:
            raise HTTPException(status_code=400, detail=f"{original} está vacío")

        stored_name = f"{uuid.uuid4().hex}{suffix}"
        (config.UPLOAD_DIR / stored_name).write_bytes(data)
        detail = ticket_service.register_attachment(
            db,
            user,
            row,
            filename=original,
            stored_name=stored_name,
            content_type=upload.content_type or "application/octet-stream",
            size=len(data),
        )
    return detail or {}


@router.get("/meta")
def meta(user: CurrentUser, db: Db) -> dict:
    is_staff = user["role"] in ("admin", "agent")
    company_id = user["company_id"]
    categories = db.execute(
        "SELECT id, name, description, color, is_active FROM categories "
        "WHERE company_id = ? AND is_active = 1 ORDER BY sort_order, name",
        (company_id,),
    ).fetchall()
    agents = (
        db.execute(
            "SELECT id, name, email, role, title, avatar_color FROM users "
            "WHERE company_id = ? AND role IN ('admin', 'agent') AND is_active = 1 "
            "ORDER BY name",
            (company_id,),
        ).fetchall()
        if is_staff
        else []
    )
    tags = db.execute(
        "SELECT tg.name, COUNT(tt.ticket_id) AS n FROM tags tg "
        "JOIN ticket_tags tt ON tt.tag_id = tg.id "
        "JOIN tickets t ON t.id = tt.ticket_id "
        "WHERE t.company_id = ? GROUP BY tg.id "
        "ORDER BY n DESC, tg.name ASC LIMIT 60",
        (company_id,),
    ).fetchall()

    now_s = utcnow().isoformat(timespec="seconds").replace("+00:00", "Z")
    badges: dict[str, int] = {}
    if is_staff:
        badges["open"] = db.execute(
            "SELECT COUNT(*) FROM tickets WHERE company_id = ? "
            "AND status IN ('open','in_progress','waiting')",
            (company_id,),
        ).fetchone()[0]
        badges["mine"] = db.execute(
            "SELECT COUNT(*) FROM tickets WHERE company_id = ? AND assignee_id = ? "
            "AND status IN ('open','in_progress','waiting')",
            (company_id, user["id"]),
        ).fetchone()[0]
        badges["unassigned"] = db.execute(
            "SELECT COUNT(*) FROM tickets WHERE company_id = ? AND assignee_id IS NULL "
            "AND status IN ('open','in_progress','waiting')",
            (company_id,),
        ).fetchone()[0]
        badges["overdue"] = db.execute(
            "SELECT COUNT(*) FROM tickets WHERE company_id = ? "
            "AND status NOT IN ('resolved','closed') "
            "AND ((first_response_at IS NULL AND response_due_at < ?) "
            "OR (resolved_at IS NULL AND resolution_due_at < ?))",
            (company_id, now_s, now_s),
        ).fetchone()[0]
    else:
        badges["open"] = db.execute(
            "SELECT COUNT(*) FROM tickets WHERE company_id = ? AND requester_id = ? "
            "AND status IN ('open','in_progress','waiting')",
            (company_id, user["id"]),
        ).fetchone()[0]

    return {
        "categories": [dict(c) for c in categories],
        "agents": [dict(a) for a in agents],
        "tags": [{"name": t["name"], "count": t["n"]} for t in tags],
        "badges": badges,
    }


# ---- Attachments -----------------------------------------------------------

attachments_router = APIRouter(prefix="/api/attachments", tags=["attachments"])


@attachments_router.get("/{attachment_id}")
def download_attachment(attachment_id: int, user: CurrentUser, db: Db) -> FileResponse:
    row = db.execute(
        "SELECT a.*, t.requester_id, t.client_id, t.company_id FROM attachments a "
        "JOIN tickets t ON t.id = a.ticket_id "
        "WHERE a.id = ? AND t.company_id = ?",
        (attachment_id, user["company_id"]),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Adjunto no encontrado")
    if user["role"] == "requester" and row["requester_id"] != user["id"]:
        allowed_via_client = False
        if row["client_id"] is not None:
            owner = db.execute(
                "SELECT 1 FROM clients WHERE id = ? AND company_id = ? AND requester_id = ?",
                (row["client_id"], user["company_id"], user["id"]),
            ).fetchone()
            allowed_via_client = owner is not None
        if not allowed_via_client:
            raise HTTPException(status_code=404, detail="Adjunto no encontrado")
    path = config.UPLOAD_DIR / row["stored_name"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="El archivo ya no está disponible")
    raw_ct = (row["content_type"] or "").split(";")[0].strip().lower()
    media_type = raw_ct if raw_ct in config.ALLOWED_UPLOAD_TYPES else "application/octet-stream"
    return FileResponse(
        path,
        media_type=media_type,
        filename=row["filename"],
        headers={"X-Content-Type-Options": "nosniff"},
    )
