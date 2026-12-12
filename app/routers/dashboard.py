"""Dashboard and notification endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.deps import CurrentUser, Db
from app.models import NotificationsReadIn
from app.services.stats import dashboard

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def get_dashboard(user: CurrentUser, db: Db) -> dict:
    return dashboard(db, user)


@router.get("/notifications")
def list_notifications(user: CurrentUser, db: Db, limit: int = 20) -> dict:
    limit = min(50, max(1, limit))
    rows = db.execute(
        "SELECT n.id, n.ticket_id, n.type, n.message, n.is_read, n.created_at, "
        "t.ref AS ticket_ref, t.subject AS ticket_subject "
        "FROM notifications n LEFT JOIN tickets t ON t.id = n.ticket_id "
        "WHERE n.user_id = ? ORDER BY n.created_at DESC, n.id DESC LIMIT ?",
        (user["id"], limit),
    ).fetchall()
    unread = db.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
        (user["id"],),
    ).fetchone()[0]
    return {
        "items": [dict(row) | {"is_read": bool(row["is_read"])} for row in rows],
        "unread": unread,
    }


@router.post("/notifications/read")
def mark_read(payload: NotificationsReadIn, user: CurrentUser, db: Db) -> dict:
    with db:
        if payload.all or not payload.ids:
            db.execute(
                "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0",
                (user["id"],),
            )
        else:
            placeholders = ",".join("?" * len(payload.ids))
            db.execute(
                f"UPDATE notifications SET is_read = 1 WHERE user_id = ? AND id IN ({placeholders})",
                [user["id"], *payload.ids],
            )
    unread = db.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
        (user["id"],),
    ).fetchone()[0]
    return {"ok": True, "unread": unread}
