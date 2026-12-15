"""End-to-end API tests for the TicketsFix backend."""

from __future__ import annotations

import pytest

from tests.conftest import DEMO, login, new_ticket


def test_public_config_and_demo_accounts(client):
    response = client.get("/api/public/config")
    assert response.status_code == 200
    data = response.json()
    assert data["site_name"] == "TicketsFix"
    assert data["demo_mode"] is True
    assert {account["role"] for account in data["demo_accounts"]} == {
        "admin", "agent", "requester"
    }


def test_login_me_and_logout(client):
    headers = login(client, "admin")
    assert headers["X-CSRF-Token"]

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    body = me.json()
    assert body["user"]["email"] == DEMO["admin"][0]
    assert body["csrf_token"] == headers["X-CSRF-Token"]
    assert "password_hash" not in body["user"]

    out = client.post("/api/auth/logout", headers=headers, json={})
    assert out.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_login_rejects_bad_password(client):
    response = client.post(
        "/api/auth/login",
        json={"email": DEMO["admin"][0], "password": "incorrecta"},
    )
    assert response.status_code == 401
    assert "incorrect" in response.json()["detail"].lower()


def test_csrf_required_for_state_changes(client):
    login(client, "admin")
    response = client.post(
        "/api/tickets",
        json={"subject": "Sin token", "description": "No debería crearse"},
    )
    assert response.status_code == 403

    response = client.post(
        "/api/tickets",
        headers={"X-CSRF-Token": "falso"},
        json={"subject": "Token falso", "description": "Tampoco"},
    )
    assert response.status_code == 403


def test_meta_and_dashboard_shape(client):
    headers = login(client, "agent")

    meta = client.get("/api/meta")
    assert meta.status_code == 200
    meta_data = meta.json()
    assert meta_data["categories"]
    assert meta_data["agents"]
    assert meta_data["badges"]["open"] > 0

    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    data = dashboard.json()
    assert data["scope"] == "team"
    assert set(data["status_counts"]) == {"open", "in_progress", "waiting", "resolved", "closed"}
    assert len(data["volume"]) == 14
    assert len(data["workload"]) >= 2
    assert data["kpis"]["open"] > 0
    assert 0 <= data["kpis"]["sla_compliance_pct"] <= 100


def test_ticket_listing_filters_and_pagination(client):
    login(client, "agent")
    response = client.get("/api/tickets?per_page=5&page=1&sort=priority")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) <= 5
    assert data["total"] >= 20
    assert data["page"] == 1

    open_only = client.get("/api/tickets?status=open&per_page=50").json()["items"]
    assert open_only and all(item["status"] == "open" for item in open_only)

    search = client.get("/api/tickets?q=exportación&per_page=50").json()["items"]
    assert search
    assert any("export" in item["subject"].lower() for item in search)

    unassigned = client.get("/api/tickets?view=unassigned&per_page=50").json()["items"]
    assert all(item["assignee"] is None for item in unassigned)


def test_ticket_lifecycle_and_audit(client):
    headers = login(client, "agent")
    ticket = new_ticket(client, headers, priority="high")
    assert ticket["ref"].startswith("TCK-")
    assert ticket["status"] == "open"
    assert ticket["sla"]["response"]["state"] in {"on_track", "at_risk"}
    assert ticket["sla"]["resolution"]["due_at"]

    detail = client.get(f"/api/tickets/{ticket['id']}").json()
    assert detail["description"] == ticket["description"]
    assert detail["events"][0]["type"] == "created"

    updated = client.patch(
        f"/api/tickets/{ticket['id']}",
        headers=headers,
        json={"status": "in_progress", "priority": "urgent", "assignee_id": 2},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["status"] == "in_progress"
    assert body["priority"] == "urgent"
    assert body["assignee"]["id"] == 2

    event_types = {event["type"] for event in body["events"]}
    assert {"status_changed", "priority_changed", "assignee_changed"} <= event_types

    resolved = client.patch(
        f"/api/tickets/{ticket['id']}", headers=headers, json={"status": "resolved"}
    )
    assert resolved.status_code == 200
    assert resolved.json()["sla"]["resolution"]["state"] in {"met", "breached"}

    invalid = client.patch(
        f"/api/tickets/{ticket['id']}", headers=headers, json={"status": "in_progress"}
    )
    assert invalid.status_code == 400


def test_comments_and_internal_notes_visibility(client):
    staff_headers = login(client, "agent")
    ticket = new_ticket(client, staff_headers)

    public = client.post(
        f"/api/tickets/{ticket['id']}/comments",
        headers=staff_headers,
        json={"body": "Respuesta pública", "is_internal": False},
    )
    assert public.status_code == 201

    internal = client.post(
        f"/api/tickets/{ticket['id']}/comments",
        headers=staff_headers,
        json={"body": "Nota interna del equipo", "is_internal": True},
    )
    assert internal.status_code == 201

    staff_detail = client.get(f"/api/tickets/{ticket['id']}").json()
    assert len(staff_detail["comments"]) == 2
    assert any(comment["is_internal"] for comment in staff_detail["comments"])


def test_requester_scope_and_permissions(client):
    requester_email, requester_password = DEMO["requester"]
    with __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(
        __import__("app.main", fromlist=["app"]).app
    ) as other:
        headers = login(other, "requester")

        tickets = other.get("/api/tickets?per_page=50").json()["items"]
        assert tickets
        assert all(item["requester"]["email"] == requester_email for item in tickets)

        # Other users' tickets must look nonexistent, not forbidden.
        assert other.get("/api/tickets/1").status_code in {200, 404}
        if tickets[0]["id"] != 1:
            assert other.get("/api/tickets/1").status_code == 404

        assert other.get("/api/users").status_code == 403
        assert other.get("/api/settings").status_code == 403
        assert other.get("/api/admin/outbox").status_code == 403

        # Requesters can create tickets but not assign them.
        created = new_ticket(other, headers, subject="Solicitud del cliente")
        assert created["requester"]["email"] == requester_email

        forbidden = other.post(
            "/api/tickets",
            headers=headers,
            json={
                "subject": "Intento de asignación",
                "description": "No permitido",
                "assignee_id": 2,
            },
        )
        assert forbidden.status_code == 403

        # Internal notes are hidden from requesters.
        detail = other.get(f"/api/tickets/{created['id']}").json()
        assert detail["events"] == []


def test_requester_can_reopen_resolved_ticket(client):
    requester_email, _ = DEMO["requester"]
    with __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(
        __import__("app.main", fromlist=["app"]).app
    ) as other:
        headers = login(other, "requester")
        own = [
            item
            for item in other.get("/api/tickets?per_page=50").json()["items"]
            if item["requester"]["email"] == requester_email
       ]
        closed = next((item for item in own if item["status"] == "resolved"), None)
        if closed is None:
            pytest.skip("No hay tickets resueltos del solicitante en la demo")

        reopened = other.patch(
            f"/api/tickets/{closed['id']}", headers=headers, json={"status": "open"}
        )
        assert reopened.status_code == 200
        assert reopened.json()["status"] == "open"

        denied = other.patch(
            f"/api/tickets/{closed['id']}", headers=headers, json={"priority": "urgent"}
        )
        assert denied.status_code == 403


def test_attachments_upload_download_and_validation(client):
    headers = login(client, "admin")
    ticket = new_ticket(client, headers)

    upload = client.post(
        f"/api/tickets/{ticket['id']}/attachments",
        headers=headers,
        files=[("files", ("informe.txt", b"contenido de prueba", "text/plain"))],
    )
    assert upload.status_code == 201, upload.text
    detail = upload.json()
    assert detail["attachments"]
    attachment = detail["attachments"][-1]
    assert attachment["filename"] == "informe.txt"
    assert attachment["size"] == len(b"contenido de prueba")

    download = client.get(f"/api/attachments/{attachment['id']}")
    assert download.status_code == 200
    assert download.content == b"contenido de prueba"

    blocked = client.post(
        f"/api/tickets/{ticket['id']}/attachments",
        headers=headers,
        files=[("files", ("script.exe", b"MZ", "application/octet-stream"))],
    )
    assert blocked.status_code == 400


def test_bulk_update(client):
    headers = login(client, "agent")
    first = new_ticket(client, headers, subject="Bulk uno")
    second = new_ticket(client, headers, subject="Bulk dos")

    response = client.post(
        "/api/tickets/bulk",
        headers=headers,
        json={"ids": [first["id"], second["id"]], "action": "assign_me"},
    )
    assert response.status_code == 200
    assert response.json()["updated"] == 2

    response = client.post(
        "/api/tickets/bulk",
        headers=headers,
        json={"ids": [first["id"], second["id"]], "action": "priority", "value": "urgent"},
    )
    assert response.json()["updated"] == 2

    detail = client.get(f"/api/tickets/{first['id']}").json()
    assert detail["priority"] == "urgent"
    assert detail["assignee"] is not None


def test_admin_users_categories_sla_and_settings(client):
    headers = login(client, "admin")

    users = client.get("/api/users").json()["items"]
    assert len(users) >= 7

    created = client.post(
        "/api/users",
        headers=headers,
        json={
            "name": "Nueva Agente",
            "email": "nueva.agente@ticketsfix.app",
            "password": "Password123!",
            "role": "agent",
            "title": "Soporte N1",
        },
    )
    assert created.status_code == 201
    user = created.json()["user"]
    assert user["role"] == "agent"

    updated = client.patch(
        f"/api/users/{user['id']}", headers=headers, json={"title": "Soporte N2"}
    )
    assert updated.status_code == 200
    assert updated.json()["user"]["title"] == "Soporte N2"

    deactivated = client.delete(f"/api/users/{user['id']}", headers=headers)
    assert deactivated.status_code == 200
    assert client.patch(
        f"/api/users/{user['id']}", headers=headers, json={"is_active": True}
    ).status_code == 200

    category = client.post(
        "/api/categories",
        headers=headers,
        json={"name": "Categoría de prueba", "color": "#123456", "sort_order": 9},
    )
    assert category.status_code == 201
    category_id = category.json()["category"]["id"]

    renamed = client.patch(
        f"/api/categories/{category_id}",
        headers=headers,
        json={"name": "Categoría renombrada", "color": "#654321", "sort_order": 9},
    )
    assert renamed.status_code == 200
    assert renamed.json()["category"]["name"] == "Categoría renombrada"
    assert client.delete(f"/api/categories/{category_id}", headers=headers).status_code == 200

    policy = client.put(
        "/api/sla-policies/urgent",
        headers=headers,
        json={"first_response_minutes": 10, "resolution_minutes": 120, "is_active": True},
    )
    assert policy.status_code == 200
    assert policy.json()["policy"]["first_response_minutes"] == 10

    general = client.put(
        "/api/settings",
        headers=headers,
        json={
            "site_name": "TicketsFix QA",
            "support_email": "qa@ticketsfix.app",
            "auto_assign": True,
        },
    )
    assert general.status_code == 200
    assert general.json()["settings"]["site_name"] == "TicketsFix QA"

    # Restore for other tests.
    client.put(
        "/api/settings",
        headers=headers,
        json={
            "site_name": "TicketsFix",
            "support_email": "service@makotech.ch",
            "auto_assign": False,
        },
    )
    client.put(
        "/api/sla-policies/urgent",
        headers=headers,
        json={"first_response_minutes": 15, "resolution_minutes": 240, "is_active": True},
    )


def test_admin_guardrails(client):
    headers = login(client, "agent")
    assert client.get("/api/settings").status_code == 403
    assert client.put(
        "/api/settings",
        headers=headers,
        json={"site_name": "Hack", "support_email": "hack@x.io", "auto_assign": False},
    ).status_code == 403
    assert client.post(
        "/api/users",
        headers=headers,
        json={"name": "Intruso", "email": "x@y.io", "password": "Password123!", "role": "admin"},
    ).status_code == 403

    admin_headers = login(client, "admin")
    me = client.get("/api/auth/me").json()["user"]
    assert client.delete(f"/api/users/{me['id']}", headers=admin_headers).status_code == 400
    assert client.patch(
        f"/api/users/{me['id']}", headers=admin_headers, json={"is_active": False}
    ).status_code == 400


def test_notifications_mark_read(client):
    headers = login(client, "agent")
    data = client.get("/api/notifications").json()
    assert "items" in data and "unread" in data
    assert data["unread"] >= 0

    response = client.post("/api/notifications/read", headers=headers, json={"all": True})
    assert response.status_code == 200
    assert response.json()["unread"] == 0
    assert client.get("/api/notifications").json()["unread"] == 0


def test_health_and_security_headers(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "ok"

    page = client.get("/")
    assert page.status_code == 200
    assert "TicketsFix" in page.text
    assert "default-src 'self'" in page.headers["Content-Security-Policy"]
    assert page.headers["X-Frame-Options"] == "DENY"
    assert page.headers["X-Content-Type-Options"] == "nosniff"

    asset = client.get("/static/js/app.js")
    assert asset.status_code == 200
    assert "javascript" in asset.headers["content-type"]


def test_profile_and_password_change(client):
    headers = login(client, "agent")
    response = client.patch(
        "/api/auth/profile", headers=headers, json={"name": "Sofía Navarro QA", "title": "Soporte N2"}
    )
    assert response.status_code == 200
    assert response.json()["user"]["name"] == "Sofía Navarro QA"

    # restore name
    client.patch(
        "/api/auth/profile", headers=headers, json={"name": "Sofía Navarro", "title": "Soporte N2"}
    )

    wrong = client.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "incorrecta", "new_password": "NuevaClave123!"},
    )
    assert wrong.status_code == 400

    changed = client.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "Agent123!", "new_password": "NuevaClave123!"},
    )
    assert changed.status_code == 200

    # Restore the demo password so the suite stays repeatable.
    client.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "NuevaClave123!", "new_password": "Agent123!"},
    )


def test_patch_tags_only_persists(client):
    """Un PATCH que solo cambia tags debe guardarse (transacción commiteada)."""
    headers = login(client, "agent")
    ticket = new_ticket(client, headers)
    tid = ticket["id"]

    resp = client.patch(f"/api/tickets/{tid}", headers=headers, json={"tags": ["impresora", "urgente"]})
    assert resp.status_code == 200, resp.text

    fresh = client.get(f"/api/tickets/{tid}", headers=headers)
    assert fresh.status_code == 200
    raw_tags = fresh.json()["tags"]
    names = sorted(t if isinstance(t, str) else t["name"] for t in raw_tags)
    assert names == ["impresora", "urgente"], names

    # Y el segundo cambio también (borrar uno)
    resp2 = client.patch(f"/api/tickets/{tid}", headers=headers, json={"tags": ["impresora"]})
    assert resp2.status_code == 200
    fresh2 = client.get(f"/api/tickets/{tid}", headers=headers)
    assert sorted(t if isinstance(t, str) else t["name"] for t in fresh2.json()["tags"]) == ["impresora"]

    # Solo tags no debe tocar campos de ticket ni romper el detalle
    assert fresh2.json()["subject"] == ticket["subject"]


def test_forgot_email_send_rate_limit(client):
    """El envío de correos tiene su propio tope por IP (bucket 'send')."""
    from tests.conftest import DEMO

    spoof = {"X-Forwarded-For": "10.99.88.77"}
    email = DEMO["admin"][0]

    # Tope de envíos: 30 permitidos, el 31.º bloqueado
    ok = 0
    last = None
    for _ in range(31):
        last = client.post("/api/auth/forgot", headers=spoof, json={"email": email})
        if last.status_code == 200:
            ok += 1
        else:
            break
    assert ok == 30, f"esperaba 30 envíos, llegué a {ok} ({last.status_code})"
    assert last.status_code == 429

    # Otra IP no se ve afectada
    other = client.post("/api/auth/forgot", json={"email": email})
    assert other.status_code == 200


def test_client_unique_per_requester_and_me_stable(client):
    """Un usuario del portal tiene UNA sola ficha de cliente (índice único)."""
    r_headers = login(client, "requester")

    first = client.get("/api/clients/me", headers=r_headers)
    assert first.status_code == 200, first.text
    second = client.get("/api/clients/me", headers=r_headers)
    assert second.json()["client"]["id"] == first.json()["client"]["id"]

    from app.db import connect

    conn = connect()
    try:
        idx = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' "
            "AND name = 'idx_clients_requester'"
        ).fetchone()
        assert idx, "falta el índice único clients(company_id, requester_id)"
        row = conn.execute(
            "SELECT company_id, requester_id, id FROM clients "
            "WHERE requester_id IS NOT NULL LIMIT 1"
        ).fetchone()
        assert row is not None
        import sqlite3 as _sq

        try:
            conn.execute(
                "INSERT INTO clients (company_id, name, requester_id, created_at, updated_at) "
                "VALUES (?, 'Duplicado', ?, '2026-01-01T00:00:00', '2026-01-01T00:00:00')",
                (row["company_id"], row["requester_id"]),
            )
        except _sq.IntegrityError:
            pass
        else:
            raise AssertionError("el índice único no impide clientes duplicados")
        conn.rollback()
    finally:
        conn.close()


def test_smtp_failure_marks_outbox_failed(client, monkeypatch):
    """Si el SMTP falla tras los reintentos, el outbox queda en 'failed' (no 'queued' eterno)."""
    from app.services import mailer

    monkeypatch.setattr(mailer, "smtp_configured", lambda: True)
    monkeypatch.setattr(mailer, "_deliver_smtp", lambda *a, **k: False)
    monkeypatch.setattr(mailer, "DELIVERY_BACKOFF", (0.0, 0.0))

    outbox_id = mailer._log_outbox("prueba@example.com", "Asunto", "Cuerpo")
    assert mailer.deliver_outbox(outbox_id) is False

    from app.db import connect

    conn = connect()
    try:
        status = conn.execute(
            "SELECT status FROM email_outbox WHERE id = ?", (outbox_id,)
        ).fetchone()[0]
    finally:
        conn.close()
    assert status == "failed", f"status={status}"

    # Y un reintento posterior sobre 'failed' no se reenvía a ciegas
    assert mailer.deliver_outbox(outbox_id) is False
