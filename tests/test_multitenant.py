"""Multi-tenant isolation, registration, superadmin and migration tests."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import _migrate, connect
from app.main import app
from app.security import hash_password, now_iso
from app.services import tenants
from tests.conftest import login, new_ticket


def _register_and_verify(
    company_name: str, name: str, email: str, password: str
) -> tuple[TestClient, dict, dict]:
    """Registra una empresa nueva, verifica su correo desde el outbox y hace login."""
    tc = TestClient(app)
    res = tc.post(
        "/api/auth/register",
        json={
            "company_name": company_name,
            "name": name,
            "email": email,
            "password": password,
        },
    )
    assert res.status_code == 201, res.text
    company = res.json()["company"]
    assert company["name"] == company_name

    # Antes de verificar, el login se bloquea con 403.
    blocked = tc.post("/api/auth/login", json={"email": email, "password": password})
    assert blocked.status_code == 403

    # Extrae el token real del outbox.
    conn = connect()
    try:
        mail = conn.execute(
            "SELECT body FROM email_outbox WHERE to_email = ? ORDER BY id DESC LIMIT 1",
            (email,),
        ).fetchone()
    finally:
        conn.close()
    assert mail is not None
    match = re.search(r"/api/auth/verify\?token=([A-Za-z0-9_-]+)", mail["body"])
    assert match, mail["body"]
    token = match.group(1)

    verified = tc.get(f"/api/auth/verify?token={token}")
    assert verified.status_code == 200
    assert "Correo confirmado" in verified.text

    logged = tc.post("/api/auth/login", json={"email": email, "password": password})
    assert logged.status_code == 200, logged.text
    body = logged.json()
    assert body["user"]["role"] == "admin"
    assert body["user"]["is_superadmin"] is False
    assert body["company"]["id"] == company["id"]
    return tc, {"X-CSRF-Token": body["csrf_token"]}, body


def test_cross_tenant_isolation(client):
    # Empresa A (demo): crea un ticket con adjunto y recoge IDs reales.
    headers_a = login(client, "admin")
    ticket_a = new_ticket(client, headers_a, subject="Secreto Empresa A", tags=["confidencial"])
    upload_a = client.post(
        f"/api/tickets/{ticket_a['id']}/attachments",
        headers=headers_a,
        files=[("files", ("secreto.txt", b"solo empresa A", "text/plain"))],
    )
    assert upload_a.status_code == 201
    attachment_a_id = upload_a.json()["attachments"][-1]["id"]

    users_a = client.get("/api/users").json()["items"]
    agent_a_id = next(u["id"] for u in users_a if u["role"] == "agent")
    cats_a = client.get("/api/categories").json()["items"]
    cat_a_id = cats_a[0]["id"]
    sla_a_before = client.get("/api/sla-policies").json()["items"]

    # Empresa B se registra desde cero.
    tc_b, headers_b, body_b = _register_and_verify(
        "Norte Tech", "Laura Norte", "laura@nortetech.example", "NortePass123!"
    )
    try:
        # Empresa B arranca con sus propias categorías, SLA y ajustes, pero 0 tickets.
        assert tc_b.get("/api/tickets").json()["total"] == 0
        assert len(tc_b.get("/api/categories").json()["items"]) == 5
        assert len(tc_b.get("/api/sla-policies").json()["items"]) == 4
        assert tc_b.get("/api/settings").json()["site_name"] == "Norte Tech"

        # No puede leer, modificar, comentar, adjuntar, descargar ni auditar nada de A.
        assert tc_b.get(f"/api/tickets/{ticket_a['id']}").status_code == 404
        assert tc_b.patch(
            f"/api/tickets/{ticket_a['id']}", headers=headers_b, json={"status": "closed"}
        ).status_code == 404
        assert tc_b.post(
            f"/api/tickets/{ticket_a['id']}/comments",
            headers=headers_b,
            json={"body": "Intrusión"},
        ).status_code == 404
        assert tc_b.post(
            f"/api/tickets/{ticket_a['id']}/attachments",
            headers=headers_b,
            files=[("files", ("hack.txt", b"x", "text/plain"))],
        ).status_code == 404
        assert tc_b.get(f"/api/attachments/{attachment_a_id}").status_code == 404
        assert tc_b.get(f"/api/admin/audit/{ticket_a['id']}").status_code == 404

        # Bulk update con ID de Empresa A no toca nada.
        bulk = tc_b.post(
            "/api/tickets/bulk",
            headers=headers_b,
            json={"ids": [ticket_a["id"]], "action": "status", "value": "closed"},
        )
        assert bulk.status_code == 200
        assert bulk.json()["updated"] == 0

        # Usuarios: solo ve a los suyos y no puede editar ni desactivar los de A.
        users_b = tc_b.get("/api/users").json()["items"]
        assert len(users_b) == 1
        assert users_b[0]["email"] == "laura@nortetech.example"
        assert tc_b.patch(
            f"/api/users/{agent_a_id}", headers=headers_b, json={"title": "Hack"}
        ).status_code == 404
        assert tc_b.delete(f"/api/users/{agent_a_id}", headers=headers_b).status_code == 404

        # Categorías y asignación cruzadas rechazadas.
        assert tc_b.post(
            "/api/tickets",
            headers=headers_b,
            json={
                "subject": "Categoría ajena",
                "description": "Debe fallar",
                "category_id": cat_a_id,
            },
        ).status_code == 400
        assert tc_b.post(
            "/api/tickets",
            headers=headers_b,
            json={
                "subject": "Agente ajeno",
                "description": "Debe fallar",
                "assignee_id": agent_a_id,
            },
        ).status_code == 400
        assert tc_b.patch(
            f"/api/categories/{cat_a_id}",
            headers=headers_b,
            json={"name": "Robada", "color": "#000000", "sort_order": 1},
        ).status_code == 404
        assert tc_b.delete(f"/api/categories/{cat_a_id}", headers=headers_b).status_code == 404

        # Meta, dashboard, activity y outbox no filtran datos de A.
        meta_b = tc_b.get("/api/meta").json()
        assert meta_b["badges"]["open"] == 0
        assert all(t["name"] != "confidencial" for t in meta_b["tags"])

        dash_b = tc_b.get("/api/dashboard").json()
        assert dash_b["kpis"]["open"] == 0
        assert len(dash_b["workload"]) == 1
        assert tc_b.get("/api/admin/activity").json()["items"] == []

        outbox_b = tc_b.get("/api/admin/outbox").json()["items"]
        assert all(m["to_email"] == "laura@nortetech.example" for m in outbox_b)

        # Cambiar SLA y ajustes en B no afecta a A.
        assert tc_b.put(
            "/api/sla-policies/urgent",
            headers=headers_b,
            json={"first_response_minutes": 99, "resolution_minutes": 999, "is_active": True},
        ).status_code == 200
        assert tc_b.put(
            "/api/settings",
            headers=headers_b,
            json={
                "site_name": "Norte Soporte",
                "support_email": "hola@nortetech.example",
                "auto_assign": True,
            },
        ).status_code == 200

        # Empresa B crea su propio ticket y A tampoco puede verlo.
        ticket_b = new_ticket(tc_b, headers_b, subject="Ticket privado de B")
        assert tc_b.get("/api/tickets").json()["total"] == 1
        assert client.get(f"/api/tickets/{ticket_b['id']}").status_code == 404
        assert client.get("/api/sla-policies").json()["items"] == sla_a_before
        assert client.get(f"/api/tickets/{ticket_a['id']}").json()["status"] == "open"

        # Un admin de empresa normal no puede acceder a /api/platform/*.
        assert tc_b.get("/api/platform/companies").status_code == 403
    finally:
        tc_b.close()


def test_superadmin_platform_companies_lifecycle(client):
    headers = login(client, "admin")
    me = client.get("/api/auth/me").json()
    assert me["user"]["is_superadmin"] is True
    own_company_id = me["company"]["id"]

    # No puede suspender su propia empresa.
    self_suspend = client.patch(
        f"/api/platform/companies/{own_company_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert self_suspend.status_code == 400

    # Crea Empresa C sin contraseña explícita → genera una segura.
    created = client.post(
        "/api/platform/companies",
        headers=headers,
        json={
            "name": "Beta Logística",
            "admin_name": "Carlos Beta",
            "admin_email": "carlos@betalog.example",
        },
    )
    assert created.status_code == 201, created.text
    data = created.json()
    company_c = data["company"]
    password_c = data["generated_password"]
    assert company_c["name"] == "Beta Logística"
    assert len(password_c) >= 8

    # El admin de Empresa C puede entrar de inmediato.
    with TestClient(app) as tc_c:
        login_c = tc_c.post(
            "/api/auth/login",
            json={"email": "carlos@betalog.example", "password": password_c},
        )
        assert login_c.status_code == 200
        assert tc_c.get("/api/auth/me").status_code == 200

        # Superadmin suspende Empresa C → cierra sesiones y bloquea login.
        suspended = client.patch(
            f"/api/platform/companies/{company_c['id']}",
            headers=headers,
            json={"is_active": False},
        )
        assert suspended.status_code == 200
        assert suspended.json()["company"]["is_active"] is False

        assert tc_c.get("/api/auth/me").status_code == 401
        blocked = tc_c.post(
            "/api/auth/login",
            json={"email": "carlos@betalog.example", "password": password_c},
        )
        assert blocked.status_code == 403

        # Superadmin reactiva y renombra Empresa C → vuelve a entrar.
        reactivated = client.patch(
            f"/api/platform/companies/{company_c['id']}",
            headers=headers,
            json={"is_active": True, "name": "Beta Global"},
        )
        assert reactivated.status_code == 200
        assert reactivated.json()["company"]["name"] == "Beta Global"

        relogin = tc_c.post(
            "/api/auth/login",
            json={"email": "carlos@betalog.example", "password": password_c},
        )
        assert relogin.status_code == 200
        assert relogin.json()["company"]["name"] == "Beta Global"

    listing = client.get("/api/platform/companies").json()
    assert listing["summary"]["companies_total"] >= 2
    assert any(c["id"] == company_c["id"] for c in listing["items"])


def test_legacy_single_tenant_db_migration(tmp_path: Path):
    """Simula la base de producción vieja (sin companies ni company_id) y verifica la migración."""
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    now = now_iso()

    conn.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'requester',
            title TEXT,
            avatar_color TEXT NOT NULL DEFAULT '#6366f1',
            is_active INTEGER NOT NULL DEFAULT 1,
            email_verified INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            last_login_at TEXT
        );
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT,
            color TEXT NOT NULL DEFAULT '#64748b',
            sort_order INTEGER NOT NULL DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sla_policies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            priority TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            first_response_minutes INTEGER NOT NULL,
            resolution_minutes INTEGER NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ref TEXT NOT NULL UNIQUE,
            subject TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            priority TEXT NOT NULL DEFAULT 'normal',
            source TEXT NOT NULL DEFAULT 'web',
            category_id INTEGER REFERENCES categories(id),
            requester_id INTEGER NOT NULL REFERENCES users(id),
            assignee_id INTEGER REFERENCES users(id),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_activity_at TEXT NOT NULL,
            first_response_at TEXT,
            resolved_at TEXT,
            closed_at TEXT,
            response_due_at TEXT,
            resolution_due_at TEXT,
            tags_cache TEXT NOT NULL DEFAULT '[]'
        );
        CREATE TABLE email_outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            to_email TEXT NOT NULL,
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            created_at TEXT NOT NULL
        );
        CREATE TABLE settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "INSERT INTO users (email, name, password_hash, role, created_at) "
        "VALUES ('admin@old.example', 'Admin Viejo', ?, 'admin', ?)",
        (hash_password("OldPass123!"), now),
    )
    conn.execute(
        "INSERT INTO categories (name, color, sort_order, created_at) "
        "VALUES ('Técnico', '#6366f1', 1, ?)",
        (now,),
    )
    conn.execute(
        "INSERT INTO sla_policies (priority, name, first_response_minutes, resolution_minutes, updated_at) "
        "VALUES ('urgent', 'Urgente', 30, 240, ?)",
        (now,),
    )
    conn.execute(
        "INSERT INTO tickets (ref, subject, description, requester_id, category_id, "
        "created_at, updated_at, last_activity_at) VALUES ('TCK-00001', 'Viejo', 'Desc', 1, 1, ?, ?, ?)",
        (now, now, now),
    )
    conn.execute("INSERT INTO settings (key, value) VALUES ('site_name', 'Mi Soporte')")
    conn.commit()

    # Ejecuta la migración dos veces para verificar idempotencia.
    _migrate(conn)
    _migrate(conn)

    # Admin existente pasó a superadmin en empresa #1.
    user = conn.execute("SELECT * FROM users WHERE email = 'admin@old.example'").fetchone()
    assert user["company_id"] == 1
    assert user["is_superadmin"] == 1

    # Ticket, categoría y SLA migrados.
    assert conn.execute("SELECT company_id FROM tickets WHERE id = 1").fetchone()[0] == 1
    assert conn.execute("SELECT company_id FROM categories WHERE id = 1").fetchone()[0] == 1
    assert conn.execute("SELECT company_id FROM sla_policies WHERE id = 1").fetchone()[0] == 1
    assert (
        conn.execute(
            "SELECT value FROM settings WHERE company_id = 1 AND key = 'site_name'"
        ).fetchone()[0]
        == "Mi Soporte"
    )

    # Crear una segunda empresa con las mismas categorías/SLA no choca con UNIQUE.
    with conn:
        company2 = tenants.create_company(conn, "Segunda Empresa")
        tenants.seed_defaults(conn, int(company2["id"]), company2["name"])
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM categories WHERE company_id = ?", (company2["id"],)
        ).fetchone()[0]
        == 5
    )
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM sla_policies WHERE company_id = ?", (company2["id"],)
        ).fetchone()[0]
        == 4
    )
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()


def test_forgot_and_reset_password_flow(client):
    tc_u, _headers_u, _body_u = _register_and_verify(
        "Reset Co", "Mario Reset", "mario@resetco.example", "OldSecret123!"
    )
    try:
        assert tc_u.get("/api/auth/me").status_code == 200

        # Email inexistente responde 200 igual (no filtra existencia de cuentas).
        ghost = tc_u.post("/api/auth/forgot", json={"email": "nadie@noexiste.example"})
        assert ghost.status_code == 200

        # Solicita recuperación en francés.
        req = tc_u.post(
            "/api/auth/forgot",
            headers={"Accept-Language": "fr-CH"},
            json={"email": "mario@resetco.example"},
        )
        assert req.status_code == 200

        conn = connect()
        try:
            mail = conn.execute(
                "SELECT subject, body FROM email_outbox WHERE to_email = ? "
                "ORDER BY id DESC LIMIT 1",
                ("mario@resetco.example",),
            ).fetchone()
        finally:
            conn.close()
        assert mail is not None
        assert "Réinitialisez" in mail["subject"]
        match = re.search(r"/#/reset\?token=([A-Za-z0-9_-]+)", mail["body"])
        assert match, mail["body"]
        token = match.group(1)

        # Token inválido rechazado.
        bad = tc_u.post(
            "/api/auth/reset", json={"token": "token-invalido-12345", "password": "NewSecret123!"}
        )
        assert bad.status_code == 400

        # Token válido cambia la contraseña y cierra sesiones anteriores.
        ok = tc_u.post("/api/auth/reset", json={"token": token, "password": "NewSecret123!"})
        assert ok.status_code == 200
        assert tc_u.get("/api/auth/me").status_code == 401

        # Reusar el mismo token falla.
        reuse = tc_u.post("/api/auth/reset", json={"token": token, "password": "OtherSecret123!"})
        assert reuse.status_code == 400

        # Contraseña vieja rechazada, nueva aceptada.
        assert tc_u.post(
            "/api/auth/login",
            json={"email": "mario@resetco.example", "password": "OldSecret123!"},
        ).status_code == 401
        assert tc_u.post(
            "/api/auth/login",
            json={"email": "mario@resetco.example", "password": "NewSecret123!"},
        ).status_code == 200
    finally:
        tc_u.close()


def test_superadmin_permanent_company_deletion(client):
    from app import config

    headers = login(client, "admin")
    me = client.get("/api/auth/me").json()
    own_id = me["company"]["id"]

    # No puede borrar su propia empresa.
    assert client.delete(f"/api/platform/companies/{own_id}", headers=headers).status_code == 400

    # Crear empresa temporal con un ticket y un archivo adjunto en disco.
    created = client.post(
        "/api/platform/companies",
        headers=headers,
        json={
            "name": "Borrar Temporal",
            "admin_name": "Elena Temp",
            "admin_email": "elena@borrar-temp.example",
            "admin_password": "TempPassword123!",
        },
    )
    assert created.status_code == 201
    company_id = created.json()["company"]["id"]

    with TestClient(app) as tc_tmp:
        logged = tc_tmp.post(
            "/api/auth/login",
            json={"email": "elena@borrar-temp.example", "password": "TempPassword123!"},
        )
        assert logged.status_code == 200
        h_tmp = {"X-CSRF-Token": logged.json()["csrf_token"]}
        ticket = new_ticket(tc_tmp, h_tmp, subject="Ticket para borrar")
        up = tc_tmp.post(
            f"/api/tickets/{ticket['id']}/attachments",
            headers=h_tmp,
            files=[("files", ("doc.txt", b"borrar este archivo", "text/plain"))],
        )
        assert up.status_code == 201

    conn = connect()
    try:
        stored = conn.execute(
            "SELECT stored_name FROM attachments WHERE ticket_id = ?", (ticket["id"],)
        ).fetchone()["stored_name"]
    finally:
        conn.close()
    assert (config.UPLOAD_DIR / stored).is_file()

    # Borrado definitivo como superadmin.
    deleted = client.delete(f"/api/platform/companies/{company_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["deleted_files"] == 1
    assert not (config.UPLOAD_DIR / stored).exists()

    conn = connect()
    try:
        assert conn.execute("SELECT 1 FROM companies WHERE id = ?", (company_id,)).fetchone() is None
        assert conn.execute("SELECT 1 FROM users WHERE company_id = ?", (company_id,)).fetchone() is None
        assert conn.execute("SELECT 1 FROM tickets WHERE company_id = ?", (company_id,)).fetchone() is None
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
