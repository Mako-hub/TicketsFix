"""Tests del lector de códigos: etiquetas, lookup y vínculo equipo-ticket."""

from __future__ import annotations

import pytest

from app.routers import equipment as equipment_router
from tests.conftest import login
from tests.test_multitenant import _register_and_verify


@pytest.fixture()
def no_network(monkeypatch):
    """Evita llamadas reales a las bases públicas durante los tests."""
    monkeypatch.setattr(equipment_router, "_facts_lookup", lambda code: None)


def test_asset_tags_lookup_and_ticket_link(client, no_network):
    admin_headers = login(client, "admin")

    first = client.post("/api/equipment", headers=admin_headers, json={"name": "Laptop QA"})
    assert first.status_code == 201, first.text
    equi = first.json()["equipment"]
    assert equi["asset_tag"] == "EQ-00001"

    second = client.post("/api/equipment", headers=admin_headers, json={"name": "Monitor QA"})
    assert second.json()["equipment"]["asset_tag"] == "EQ-00002"

    # Etiqueta duplicada dentro de la empresa -> 400 traducible
    dup = client.post(
        "/api/equipment", headers=admin_headers, json={"name": "Otro", "asset_tag": "eq-00001"}
    )
    assert dup.status_code == 400
    assert dup.json()["detail"] == "err_equip_tag_dup"

    # Búsqueda por etiqueta (sin distinguir mayúsculas) y por nº de serie.
    by_tag = client.get("/api/equipment/lookup?code=eq-00001")
    assert by_tag.status_code == 200
    assert by_tag.json()["match"] == "inventory"
    assert by_tag.json()["equipment"]["id"] == equi["id"]

    client.patch(
        f"/api/equipment/{equi['id']}",
        headers=admin_headers,
        json={"serial_number": "SN-ABC-123", "barcode": "4006381333931"},
    )
    by_serial = client.get("/api/equipment/lookup?code=sn-abc-123")
    assert by_serial.json()["equipment"]["id"] == equi["id"]
    by_ean = client.get("/api/equipment/lookup?code=4006381333931")
    assert by_ean.json()["equipment"]["id"] == equi["id"]

    # QR con URL completa -> se extrae el código.
    url = "https://ticketsfix.makotech.ch/#/equipment?scan=EQ-00002"
    by_url = client.get("/api/equipment/lookup", params={"code": url})
    assert by_url.json()["equipment"]["id"] == second.json()["equipment"]["id"]

    # Código desconocido: sin sugerencia (sin red) pero respuesta válida.
    unknown = client.get("/api/equipment/lookup?code=9999999999999")
    assert unknown.status_code == 200
    assert unknown.json()["equipment"] is None
    assert unknown.json()["suggestion"] is None

    # Ticket vinculado al equipo.
    ticket = client.post(
        "/api/tickets",
        headers=admin_headers,
        json={
            "subject": "Portátil no arranca",
            "description": "Pantalla negra al encender.",
            "equipment_id": equi["id"],
        },
    )
    assert ticket.status_code == 201, ticket.text
    body = ticket.json()
    assert body["equipment"]["id"] == equi["id"]
    assert body["equipment"]["asset_tag"] == "EQ-00001"
    assert body["equipment"]["name"] == "Laptop QA"

    # El listado también lo expone (chip en la tabla de tickets).
    listed = client.get("/api/tickets").json()["items"]
    assert any(item["equipment"] and item["equipment"]["id"] == equi["id"] for item in listed)

    # Cambiar el equipo del ticket y quitarlo.
    other_id = second.json()["equipment"]["id"]
    moved = client.patch(
        f"/api/tickets/{body['id']}", headers=admin_headers, json={"equipment_id": other_id}
    )
    assert moved.json()["equipment"]["id"] == other_id
    cleared = client.patch(
        f"/api/tickets/{body['id']}", headers=admin_headers, json={"equipment_id": None}
    )
    assert cleared.json()["equipment"] is None

    # Al borrar el equipo, el ticket queda sin equipo (ON DELETE SET NULL).
    client.patch(
        f"/api/tickets/{body['id']}", headers=admin_headers, json={"equipment_id": equi["id"]}
    )
    assert client.delete(f"/api/equipment/{equi['id']}", headers=admin_headers).status_code == 200
    after = client.get(f"/api/tickets/{body['id']}").json()
    assert after["equipment"] is None


def test_lookup_is_tenant_scoped(client, no_network):
    admin_headers = login(client, "admin")
    mine = client.post("/api/equipment", headers=admin_headers, json={"name": "Servidor A"}).json()
    tag = mine["equipment"]["asset_tag"]

    tc_b, headers_b, body_b = _register_and_verify(
        "Lector Co", "Lia B", "lia@lector.example", "LectorPass123!"
    )
    try:
        # Empresa nueva: secuencia propia y sin acceso al equipamiento ajeno.
        theirs = tc_b.post("/api/equipment", headers=headers_b, json={"name": "Servidor B"})
        assert theirs.status_code == 201
        assert theirs.json()["equipment"]["asset_tag"] == "EQ-00001"

        foreign = tc_b.get(f"/api/equipment/lookup?code={tag}")
        assert foreign.status_code == 200
        assert foreign.json()["equipment"] is None

        assert tc_b.get(f"/api/equipment/{mine['equipment']['id']}").status_code == 404
        assert tc_b.patch(
            f"/api/equipment/{mine['equipment']['id']}",
            headers=headers_b,
            json={"status": "lost"},
        ).status_code == 404

        # No se puede vincular un ticket a un equipo de otra empresa.
        bad = tc_b.post(
            "/api/tickets",
            headers=headers_b,
            json={
                "subject": "Intento cruzado",
                "description": "Equipo ajeno",
                "equipment_id": mine["equipment"]["id"],
            },
        )
        assert bad.status_code == 400
    finally:
        tc_b.close()


def test_requester_cannot_scan_or_link(client, no_network):
    with __import__("fastapi").testclient.TestClient(__import__("app.main", fromlist=["app"]).app) as tc:
        headers = login(tc, "requester")
        assert tc.get("/api/equipment/lookup?code=EQ-00001").status_code == 403
        mine = tc.get("/api/tickets").json()["items"][0]
        blocked = tc.patch(
            f"/api/tickets/{mine['id']}", headers=headers, json={"equipment_id": 1}
        )
        assert blocked.status_code == 403
