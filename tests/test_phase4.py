"""Phase 4 hardening & performance tests."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.db import connect
from app.main import app
from tests.conftest import login, new_ticket


def test_docs_disabled_by_default(client):
    """Swagger /docs y /openapi.json deben estar deshabilitados por defecto."""
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/redoc").status_code == 404


def test_verify_does_not_reactivate_deactivated_user(client):
    """Visitar el enlace de verificación no puede reactivar una cuenta desactivada por admin."""
    email = "desactivado@phase4.example"
    reg = client.post(
        "/api/auth/register",
        headers={"X-Forwarded-For": "10.204.0.1"},
        json={
            "company_name": "Phase4 Verify Co",
            "name": "Usuario Desactivado",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text

    conn = connect()
    try:
        mail = conn.execute(
            "SELECT body FROM email_outbox WHERE to_email = ? ORDER BY id DESC LIMIT 1",
            (email,),
        ).fetchone()
        assert mail is not None
        match = re.search(r"token=([A-Za-z0-9_-]+)", mail["body"])
        assert match is not None
        token = match.group(1)

        # Un admin desactiva la cuenta antes de que el usuario verifique su correo
        with conn:
            conn.execute("UPDATE users SET is_active = 0 WHERE email = ?", (email,))
    finally:
        conn.close()

    verify = client.get(f"/api/auth/verify?token={token}")
    assert verify.status_code == 200

    # El email queda verificado, pero la cuenta sigue desactivada y no puede entrar
    conn = connect()
    try:
        user = conn.execute(
            "SELECT email_verified, is_active FROM users WHERE email = ?", (email,)
        ).fetchone()
        assert user["email_verified"] == 1
        assert user["is_active"] == 0
    finally:
        conn.close()

    login_resp = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": "10.204.0.2"},
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 401


def test_attachment_download_allows_client_owner_and_sanitizes_media_type(client):
    """El requester dueño vía ficha de cliente puede descargar adjuntos y el MIME raro se sanea."""
    # Asegurar que el requester tiene ficha de cliente asociada
    with TestClient(app) as tc_req:
        login(tc_req, "requester")
        me_cli = tc_req.get("/api/clients/me")
        assert me_cli.status_code == 200, me_cli.text
        client_id = me_cli.json()["client"]["id"]

        # Un agente abre un ticket a nombre de ese cliente (requester_id = agente) y sube un .txt
        a_headers = login(client, "agent")
        tk = new_ticket(
            client,
            a_headers,
            subject="Ticket con adjunto de cliente",
            client_id=client_id,
        )
        tid = tk["id"]
        up = client.post(
            f"/api/tickets/{tid}/attachments",
            headers=a_headers,
            files=[("files", ("log.txt", b"contenido seguro", "text/html"))],
        )
        assert up.status_code == 201, up.text
        att_id = up.json()["attachments"][0]["id"]

        # El cliente del portal puede descargarlo y el media_type malicioso ('text/html') se sanea
        dl = tc_req.get(f"/api/attachments/{att_id}")
        assert dl.status_code == 200, dl.text
        assert dl.content == b"contenido seguro"
        assert "text/html" not in dl.headers.get("content-type", "")
        assert dl.headers.get("content-type", "").startswith("application/octet-stream")


def test_clients_and_equipment_respect_limit_and_dashboard_ok(client):
    """Los listados aceptan limit acotado y el dashboard sigue devolviendo previews completos."""
    headers = login(client, "admin")
    cli = client.get("/api/clients?limit=1", headers=headers)
    assert cli.status_code == 200
    assert len(cli.json()["items"]) <= 1

    eq = client.get("/api/equipment?limit=1", headers=headers)
    assert eq.status_code == 200
    assert len(eq.json()["items"]) <= 1

    dash = client.get("/api/dashboard", headers=headers)
    assert dash.status_code == 200
    body = dash.json()
    assert "kpis" in body and "recent" in body and "my_queue" in body
