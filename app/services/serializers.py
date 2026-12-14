"""Row -> JSON serializers."""

from __future__ import annotations

import json
from datetime import datetime

from app.sla import serialize_sla


def user_ref(row: dict, prefix: str) -> dict | None:
    user_id = row.get(f"{prefix}_id")
    if not user_id:
        return None
    return {
        "id": user_id,
        "name": row.get(f"{prefix}_name"),
        "email": row.get(f"{prefix}_email"),
        "avatar_color": row.get(f"{prefix}_color"),
    }


def ticket_summary(
    row: dict,
    *,
    tags: list[str],
    comments_count: int,
    attachments_count: int,
    now: datetime,
) -> dict:
    return {
        "id": row["id"],
        "ref": row["ref"],
        "subject": row["subject"],
        "status": row["status"],
        "priority": row["priority"],
        "source": row["source"],
        "category": (
            {
                "id": row["category_id"],
                "name": row["category_name"],
                "color": row["category_color"],
            }
            if row.get("category_id")
            else None
        ),
        "requester": user_ref(row, "requester"),
        "assignee": user_ref(row, "assignee"),
        "client": (
            {
                "id": row.get("client_id"),
                "name": row.get("client_name"),
                "contact_name": row.get("client_contact"),
                "phone": row.get("client_phone"),
                "email": row.get("client_email"),
            }
            if row.get("client_id")
            else None
        ),
        "equipment": (
            {
                "id": row["equipment_id"],
                "name": row.get("equipment_name"),
                "asset_tag": row.get("equipment_tag"),
                "kind": row.get("equipment_kind"),
                "brand": row.get("equipment_brand"),
                "model": row.get("equipment_model"),
                "serial_number": row.get("equipment_serial"),
                "prontofix_id": row.get("equipment_prontofix_id"),
                "client_id": row.get("equipment_client_id"),
            }
            if row.get("equipment_id")
            else None
        ),
        "tags": tags,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "last_activity_at": row["last_activity_at"],
        "sla": serialize_sla(row, now),
        "comments_count": comments_count,
        "attachments_count": attachments_count,
    }


def comment_item(row: dict) -> dict:
    return {
        "id": row["id"],
        "body": row["body"],
        "is_internal": bool(row["is_internal"]),
        "created_at": row["created_at"],
        "edited_at": row["edited_at"],
        "author": {
            "id": row["author_id"],
            "name": row["author_name"],
            "role": row["author_role"],
            "avatar_color": row["author_color"],
        },
    }


def event_item(row: dict) -> dict:
    try:
        meta = json.loads(row["meta"] or "{}")
    except (ValueError, TypeError):
        meta = {}
    return {
        "id": row["id"],
        "type": row["type"],
        "field": row["field"],
        "old_value": row["old_value"],
        "new_value": row["new_value"],
        "meta": meta,
        "created_at": row["created_at"],
        "actor": (
            {
                "id": row["actor_id"],
                "name": row["actor_name"],
                "avatar_color": row["actor_color"],
            }
            if row["actor_id"]
            else None
        ),
    }


def attachment_item(row: dict) -> dict:
    return {
        "id": row["id"],
        "filename": row["filename"],
        "content_type": row["content_type"],
        "size": row["size"],
        "created_at": row["created_at"],
        "ticket_id": row["ticket_id"],
        "comment_id": row["comment_id"],
        "uploaded_by": {
            "id": row["uploader_id"],
            "name": row["uploader_name"],
            "avatar_color": row["uploader_color"],
        },
    }
