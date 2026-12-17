"""Server-to-server contact form intake (makotech.ch -> TicketsFix)."""

from __future__ import annotations

from app import config
from app.db import connect
from app.security import now_iso
from tests.conftest import login

KEY = "test-intake-key-0123456789abcdef"
HEADERS = {"X-Intake-Key": KEY}


def _payload(**overrides) -> dict:
    payload = {
        "name": "Laura Meier · Estudio X",
        "email": "laura.meier@example.ch",
        "platform": "Linux",
        "type": "service",
        "details": "El servidor no arranca tras la actualización del kernel.",
        "lang": "ES",
    }
    payload.update(overrides)
    return payload


def _configure(monkeypatch) -> None:
    monkeypatch.setattr(config, "INTAKE_API_KEY", KEY)
    monkeypatch.setattr(config, "INTAKE_COMPANY_ID", 0)
    monkeypatch.setattr(config, "INTAKE_COMPANY_SLUG", "")
    monkeypatch.setattr(config, "INTAKE_ACTOR_EMAIL", "web-intake@makotech.invalid")
    monkeypatch.setattr(config, "INTAKE_ACTOR_NAME", "Formulario web · makotech.ch")


def test_intake_disabled_without_key(client, monkeypatch):
    monkeypatch.setattr(config, "INTAKE_API_KEY", "")
    response = client.post("/api/intake/contact", headers=HEADERS, json=_payload())
    assert response.status_code == 503


def test_intake_requires_valid_key(client, monkeypatch):
    _configure(monkeypatch)

    missing = client.post("/api/intake/contact", json=_payload())
    assert missing.status_code == 401

    wrong = client.post(
        "/api/intake/contact",
        headers={"X-Intake-Key": "clave-incorrecta-0123456789abcdef"},
        json=_payload(),
    )
    assert wrong.status_code == 401


def test_intake_creates_real_ticket_client_and_confirmation(client, monkeypatch):
    _configure(monkeypatch)
    email = "intake.creates@example.ch"
    response = client.post(
        "/api/intake/contact",
        headers=HEADERS,
        json=_payload(email=email, lang="EN", type="service-rca"),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["ok"] is True
    assert data["ticket_ref"].startswith("TCK-")
    assert data["ticket_id"] > 0

    # Ticket visible para el equipo, con cliente y trazabilidad del formulario.
    headers = login(client, "admin")
    detail = client.get(f"/api/tickets/{data['ticket_id']}")
    assert detail.status_code == 200, detail.text
    ticket = detail.json()
    assert ticket["ref"] == data["ticket_ref"]
    assert ticket["source"] == "web"
    assert ticket["priority"] == "normal"
    assert ticket["requester"]["email"] == config.INTAKE_ACTOR_EMAIL
    assert ticket["client"]["name"] == "Laura Meier · Estudio X"
    assert ticket["client"]["email"] == email
    assert "[makotech.ch] [Linux]" in ticket["subject"]
    assert "Investigación de causa raíz" in ticket["subject"]
    assert "El servidor no arranca" in ticket["description"]
    assert email in ticket["description"]
    assert {"makotech.ch", "formulario-web", "rca"}.issubset(set(ticket["tags"]))
    assert ticket["description"] == ticket["description"].strip()
    assert ticket["comments"] == []
    assert ticket["events"][0]["type"] == "created"

    conn = connect()
    try:
        client_row = conn.execute(
            "SELECT id, name, email, requester_id FROM clients WHERE email = ?",
            (email,),
        ).fetchone()
        assert client_row is not None
        assert client_row["requester_id"] is None
        assert client_row["id"] == ticket["client"]["id"]

        mail = conn.execute(
            "SELECT to_email, subject, body, status FROM email_outbox "
            "WHERE to_email = ? ORDER BY id DESC LIMIT 1",
            (email,),
        ).fetchone()
        assert mail is not None
        assert mail["status"] == "queued"
        assert data["ticket_ref"] in mail["subject"]
        assert "Our team will review it" in mail["body"]
    finally:
        conn.close()

    # La sesión admin no debe verse afectada por el intake anónimo.
    assert headers["X-CSRF-Token"]


def test_intake_reuses_client_for_repeated_email(client, monkeypatch):
    _configure(monkeypatch)
    email = "intake.repeat@example.ch"
    first = client.post("/api/intake/contact", headers=HEADERS, json=_payload(email=email))
    second = client.post(
        "/api/intake/contact",
        headers=HEADERS,
        json=_payload(email=email.upper(), name="Laura Meier", type="info-audit"),
    )
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["ticket_ref"] != second.json()["ticket_ref"]

    conn = connect()
    try:
        clients = conn.execute(
            "SELECT id FROM clients WHERE lower(email) = lower(?)", (email,)
        ).fetchall()
        assert len(clients) == 1
        client_id = clients[0]["id"]
        tickets = conn.execute(
            "SELECT id FROM tickets WHERE client_id = ? ORDER BY id", (client_id,)
        ).fetchall()
        assert {first.json()["ticket_id"], second.json()["ticket_id"]} == {
            row["id"] for row in tickets
        }
        assert conn.execute(
            "SELECT COUNT(*) FROM users WHERE email = ?", (config.INTAKE_ACTOR_EMAIL,)
        ).fetchone()[0] == 1
    finally:
        conn.close()


def test_intake_validates_payload(client, monkeypatch):
    _configure(monkeypatch)

    bad_type = client.post(
        "/api/intake/contact", headers=HEADERS, json=_payload(type="desconocido")
    )
    assert bad_type.status_code == 422

    bad_email = client.post(
        "/api/intake/contact", headers=HEADERS, json=_payload(email="no-es-email")
    )
    assert bad_email.status_code == 422

    empty_details = client.post(
        "/api/intake/contact", headers=HEADERS, json=_payload(details="   ")
    )
    assert empty_details.status_code == 422


def test_intake_targets_configured_company_and_isolates_clients(client, monkeypatch):
    _configure(monkeypatch)
    email = "intake.scoped@example.ch"
    first = client.post("/api/intake/contact", headers=HEADERS, json=_payload(email=email))
    assert first.status_code == 201, first.text

    conn = connect()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO companies (name, slug, is_active, created_at) "
                "VALUES (?, ?, 1, ?)",
                ("Intake Ziel", "intake-ziel", now_iso()),
            )
        company_id = int(cur.lastrowid)
    finally:
        conn.close()

    monkeypatch.setattr(config, "INTAKE_COMPANY_ID", company_id)
    monkeypatch.setattr(config, "INTAKE_ACTOR_EMAIL", "web-intake-ziel@makotech.invalid")
    second = client.post(
        "/api/intake/contact",
        headers=HEADERS,
        json=_payload(email=email, name="Zweite Anfrage"),
    )
    assert second.status_code == 201, second.text

    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, company_id FROM clients WHERE lower(email) = lower(?) ORDER BY company_id",
            (email,),
        ).fetchall()
        assert len(rows) == 2
        assert {row["company_id"] for row in rows} == {1, company_id}

        ticket = conn.execute(
            "SELECT id, company_id, client_id, requester_id FROM tickets WHERE id = ?",
            (second.json()["ticket_id"],),
        ).fetchone()
        assert ticket["company_id"] == company_id
        target_client = next(row for row in rows if row["company_id"] == company_id)
        assert ticket["client_id"] == target_client["id"]

        actor = conn.execute(
            "SELECT company_id, role, is_active FROM users WHERE email = ?",
            (config.INTAKE_ACTOR_EMAIL,),
        ).fetchone()
        assert actor["company_id"] == company_id
        assert actor["role"] == "requester"
        assert actor["is_active"] == 1
    finally:
        conn.close()

    # Empresa inexistente: el intake falla cerrado en vez de crear en otra empresa.
    monkeypatch.setattr(config, "INTAKE_COMPANY_ID", 999999)
    missing = client.post("/api/intake/contact", headers=HEADERS, json=_payload(email=email))
    assert missing.status_code == 503
