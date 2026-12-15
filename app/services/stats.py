"""Dashboard aggregates."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from app.security import iso, utcnow
from app.services.tickets import ACTIVE_STATUSES, list_tickets

OVERDUE_SQL = (
    "t.status NOT IN ('resolved', 'closed') AND "
    "((t.first_response_at IS NULL AND t.response_due_at IS NOT NULL "
    "AND t.response_due_at < ?) OR (t.resolved_at IS NULL "
    "AND t.resolution_due_at IS NOT NULL AND t.resolution_due_at < ?))"
)


def dashboard(conn: sqlite3.Connection, user: dict) -> dict:
    is_staff = user["role"] in ("admin", "agent")
    company_id = user["company_id"]
    now = utcnow()
    now_s = iso(now)
    scope_where = " AND t.company_id = ?" if is_staff else " AND t.company_id = ? AND t.requester_id = ?"
    scope_params: list[object] = [company_id] if is_staff else [company_id, user["id"]]
    active_marks = ",".join("?" * len(ACTIVE_STATUSES))
    active_params = list(ACTIVE_STATUSES)

    def scalar(sql: str, params: list[object] | tuple = ()) -> int:
        row = conn.execute(sql, params).fetchone()
        return int(row[0] or 0) if row else 0

    status_rows = conn.execute(
        "SELECT status, COUNT(*) AS n FROM tickets t WHERE 1=1"
        + scope_where
        + " GROUP BY status",
        scope_params,
    ).fetchall()
    status_counts = {status: 0 for status in ("open", "in_progress", "waiting", "resolved", "closed")}
    for row in status_rows:
        status_counts[row["status"]] = row["n"]

    priority_rows = conn.execute(
        f"SELECT priority, COUNT(*) AS n FROM tickets t WHERE t.status IN ({active_marks})"
        + scope_where
        + " GROUP BY priority",
        [*active_params, *scope_params],
    ).fetchall()
    priority_counts = {p: 0 for p in ("low", "normal", "high", "urgent")}
    for row in priority_rows:
        priority_counts[row["priority"]] = row["n"]

    open_count = sum(status_counts[s] for s in ACTIVE_STATUSES)
    unassigned = (
        scalar(
            f"SELECT COUNT(*) FROM tickets t WHERE t.company_id = ? "
            f"AND t.status IN ({active_marks}) AND t.assignee_id IS NULL",
            [company_id, *active_params],
        )
        if is_staff
        else 0
    )
    overdue = scalar(
        f"SELECT COUNT(*) FROM tickets t WHERE {OVERDUE_SQL}" + scope_where,
        [now_s, now_s, *scope_params],
    )
    at_risk = scalar(
        f"SELECT COUNT(*) FROM tickets t WHERE t.status IN ({active_marks}) "
        "AND NOT (" + OVERDUE_SQL + ") "
        "AND t.resolution_due_at IS NOT NULL "
        "AND julianday(t.resolution_due_at) > julianday(?) "
        "AND julianday(?) >= julianday(t.resolution_due_at) - 0.2 * "
        "(julianday(t.resolution_due_at) - julianday(t.created_at))"
        + scope_where,
        [*active_params, now_s, now_s, now_s, now_s, *scope_params],
    )

    since_30 = iso(now - timedelta(days=30))
    since_7 = iso(now - timedelta(days=7))

    resolved_30 = scalar(
        "SELECT COUNT(*) FROM tickets t WHERE COALESCE(t.resolved_at, t.closed_at) >= ?"
        + scope_where,
        [since_30, *scope_params],
    )
    created_7 = scalar(
        "SELECT COUNT(*) FROM tickets t WHERE t.created_at >= ?" + scope_where,
        [since_7, *scope_params],
    )
    resolved_7 = scalar(
        "SELECT COUNT(*) FROM tickets t WHERE COALESCE(t.resolved_at, t.closed_at) >= ?"
        + scope_where,
        [since_7, *scope_params],
    )

    first_response_row = conn.execute(
        "SELECT AVG((julianday(t.first_response_at) - julianday(t.created_at)) * 1440) AS avg "
        "FROM tickets t WHERE t.first_response_at IS NOT NULL AND t.created_at >= ?"
        + scope_where,
        [since_30, *scope_params],
    ).fetchone()
    resolution_row = conn.execute(
        "SELECT AVG((julianday(COALESCE(t.resolved_at, t.closed_at)) - julianday(t.created_at)) * 1440) AS avg "
        "FROM tickets t WHERE COALESCE(t.resolved_at, t.closed_at) IS NOT NULL "
        "AND t.created_at >= ?" + scope_where,
        [since_30, *scope_params],
    ).fetchone()
    compliance_row = conn.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN COALESCE(t.resolved_at, t.closed_at) <= t.resolution_due_at THEN 1 ELSE 0 END) AS met "
        "FROM tickets t WHERE COALESCE(t.resolved_at, t.closed_at) IS NOT NULL "
        "AND COALESCE(t.resolved_at, t.closed_at) >= ? AND t.resolution_due_at IS NOT NULL"
        + scope_where,
        [since_30, *scope_params],
    ).fetchone()
    compliance = None
    if compliance_row and compliance_row["total"]:
        compliance = round(100.0 * (compliance_row["met"] or 0) / compliance_row["total"], 1)

    volume: list[dict] = []
    day_counts_created = {
        row["day"]: row["n"]
        for row in conn.execute(
            "SELECT substr(t.created_at, 1, 10) AS day, COUNT(*) AS n FROM tickets t "
            "WHERE t.created_at >= ?" + scope_where + " GROUP BY day",
            [iso(now - timedelta(days=14)), *scope_params],
        ).fetchall()
    }
    day_counts_resolved = {
        row["day"]: row["n"]
        for row in conn.execute(
            "SELECT substr(COALESCE(t.resolved_at, t.closed_at), 1, 10) AS day, COUNT(*) AS n "
            "FROM tickets t WHERE COALESCE(t.resolved_at, t.closed_at) >= ?"
            + scope_where
            + " GROUP BY day",
            [iso(now - timedelta(days=14)), *scope_params],
        ).fetchall()
    }
    for offset in range(13, -1, -1):
        day = iso(now - timedelta(days=offset))[:10]
        volume.append(
            {
                "date": day,
                "created": day_counts_created.get(day, 0),
                "resolved": day_counts_resolved.get(day, 0),
            }
        )

    workload: list[dict] = []
    if is_staff:
        rows = conn.execute(
            "SELECT u.id, u.name, u.avatar_color, "
            "COUNT(t.id) AS active, "
            "SUM(CASE WHEN " + OVERDUE_SQL + " THEN 1 ELSE 0 END) AS overdue "
            "FROM users u LEFT JOIN tickets t ON t.assignee_id = u.id "
            "AND t.company_id = u.company_id "
            f"AND t.status IN ({active_marks}) "
            "WHERE u.company_id = ? AND u.role IN ('admin', 'agent') AND u.is_active = 1 "
            "GROUP BY u.id ORDER BY active DESC, u.name ASC",
            [now_s, now_s, *active_params, company_id],
        ).fetchall()
        workload = [
            {
                "id": row["id"],
                "name": row["name"],
                "avatar_color": row["avatar_color"],
                "active": row["active"],
                "overdue": row["overdue"] or 0,
            }
            for row in rows
        ]

    category_rows = conn.execute(
        f"SELECT c.id, c.name, c.color, COUNT(t.id) AS n FROM categories c "
        f"LEFT JOIN tickets t ON t.category_id = c.id AND t.company_id = c.company_id "
        f"AND t.status IN ({active_marks}) "
        "WHERE c.company_id = ? AND c.is_active = 1" + scope_where + " GROUP BY c.id ORDER BY n DESC, c.name ASC",
        [*active_params, company_id, *scope_params],
    ).fetchall()
    categories = [
        {"id": r["id"], "name": r["name"], "color": r["color"], "count": r["n"]}
        for r in category_rows
        if r["n"] > 0
    ]

    recent = list_tickets(conn, user, sort="updated", per_page=7, with_total=False)["items"]
    my_queue = list_tickets(
        conn, user, view="mine" if is_staff else None, sort="priority", per_page=5, with_total=False
    )["items"]
    unassigned_preview = (
        list_tickets(
            conn, user, view="unassigned", sort="priority", per_page=5, with_total=False
        )["items"]
        if is_staff
        else []
    )

    return {
        "scope": "team" if is_staff else "personal",
        "generated_at": now_s,
        "kpis": {
            "open": open_count,
            "unassigned": unassigned,
            "overdue": overdue,
            "at_risk": at_risk,
            "resolved_30d": resolved_30,
            "created_7d": created_7,
            "resolved_7d": resolved_7,
            "avg_first_response_minutes": (
                round(first_response_row["avg"], 1)
                if first_response_row and first_response_row["avg"] is not None
                else None
            ),
            "avg_resolution_minutes": (
                round(resolution_row["avg"], 1)
                if resolution_row and resolution_row["avg"] is not None
                else None
            ),
            "sla_compliance_pct": compliance,
        },
        "status_counts": status_counts,
        "priority_counts": priority_counts,
        "volume": volume,
        "workload": workload,
        "categories": categories,
        "recent": recent,
        "my_queue": my_queue,
        "unassigned_preview": unassigned_preview,
    }
