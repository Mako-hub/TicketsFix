"""SLA calculations.

SLA targets are stored on the ticket at creation time, so later policy edits
never rewrite history. Breach/at-risk state is always derived from the clock,
which means no background job is needed.
"""

from __future__ import annotations

from datetime import datetime

from app.security import parse_iso

AT_RISK_RATIO = 0.2


def state_for(
    due: datetime | None,
    met_at: datetime | None,
    now: datetime,
    created: datetime,
) -> str:
    if due is None:
        return "none"
    if met_at is not None:
        return "met" if met_at <= due else "breached"
    if now >= due:
        return "breached"
    total = (due - created).total_seconds()
    remaining = (due - now).total_seconds()
    if total > 0 and remaining <= total * AT_RISK_RATIO:
        return "at_risk"
    return "on_track"


def _clock(row: dict, now: datetime) -> dict:
    created = parse_iso(row.get("created_at")) or now
    response_due = parse_iso(row.get("response_due_at"))
    resolution_due = parse_iso(row.get("resolution_due_at"))
    first_response = parse_iso(row.get("first_response_at"))
    resolved = parse_iso(row.get("resolved_at"))
    closed = parse_iso(row.get("closed_at"))

    response_state = state_for(response_due, first_response, now, created)
    # A closed ticket with no explicit resolution counts the close as resolution.
    resolution_met = resolved or closed
    resolution_state = state_for(resolution_due, resolution_met, now, created)

    response_remaining = int((response_due - now).total_seconds()) if response_due else None
    resolution_remaining = int((resolution_due - now).total_seconds()) if resolution_due else None

    states = [s for s in (response_state, resolution_state) if s not in ("none",)]
    if "breached" in states:
        overall = "breached"
    elif "at_risk" in states:
        overall = "at_risk"
    elif states and all(s == "met" for s in states):
        overall = "met"
    elif states:
        overall = "on_track"
    else:
        overall = "none"

    return {
        "response": {
            "due_at": row.get("response_due_at"),
            "met_at": row.get("first_response_at"),
            "state": response_state,
            "remaining_seconds": response_remaining,
        },
        "resolution": {
            "due_at": row.get("resolution_due_at"),
            "met_at": row.get("resolved_at") or row.get("closed_at"),
            "state": resolution_state,
            "remaining_seconds": resolution_remaining,
        },
        "overall": overall,
    }


def serialize_sla(row: dict, now: datetime) -> dict:
    return _clock(row, now)
