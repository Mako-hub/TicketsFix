"""Tests for the Equipment & Clients modules: CRUD, permissions, and multi-tenant isolation."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import login
from tests.test_multitenant import _register_and_verify


def test_equipment_crud_permissions_and_isolation(client):
    admin_headers = login(client, "admin")

    # 1. Crear un cliente
    created_cli = client.post(
        "/api/clients",
        headers=admin_headers,
        json={
            "name": "Taller Mecánico Rueda",
            "contact_name": "Pedro Rueda",
            "phone": "+34 600 111 222",
            "email": "pedro@rueda.es",
            "notes": "Cliente habitual",
        },
    )
    assert created_cli.status_code == 201, created_cli.text
    cli = created_cli.json()["client"]
    assert cli["name"] == "Taller Mecánico Rueda"

    # 2. Admin crea un equipo para ese cliente
    created_eq = client.post(
        "/api/equipment",
        headers=admin_headers,
        json={
            "client_id": cli["id"],
            "name": "Impresora Facturas",
            "kind": "printer",
            "brand": "Epson",
            "model": "TM-T20III",
            "serial_number": "SN-EPSON-01",
            "status": "active",
            "purchase_date": "2026-01-15",
            "warranty_until": "2029-01-15",
            "notes": "Junto a la caja",
        },
    )
    assert created_eq.status_code == 201, created_eq.text
    equip = created_eq.json()["equipment"]
    assert equip["name"] == "Impresora Facturas"
    assert equip["client_id"] == cli["id"]
    assert equip["kind"] == "printer"

    # 3. Agente/empleado puede listar, consultar y crear equipos de clientes
    with TestClient(app) as tc_agent:
        ag_headers = login(tc_agent, "agent")
        assert tc_agent.get("/api/equipment").status_code == 200
        assert tc_agent.get(f"/api/equipment/{equip['id']}").status_code == 200
        # Empleado puede registrar equipo del cliente
        ag_created = tc_agent.post(
            "/api/equipment",
            headers=ag_headers,
            json={
                "client_id": cli["id"],
                "name": "Monitor Mostrador",
                "kind": "monitor",
                "brand": "LG",
            },
        )
        assert ag_created.status_code == 201

    # 4. Solicitante (cliente con cuenta en portal) solo ve sus propios equipos
    with TestClient(app) as tc_req:
        req_headers = login(tc_req, "requester")
        # El endpoint responde 200 pero solo con sus equipos propios (no los de Pedro)
        req_items = tc_req.get("/api/equipment").json()["items"]
        assert all(it["client_id"] != cli["id"] for it in req_items)
        # No puede ver (404) ni editar (403, solo staff) el equipo de otro cliente
        assert tc_req.get(f"/api/equipment/{equip['id']}").status_code == 404
        assert tc_req.patch(
            f"/api/equipment/{equip['id']}", headers=req_headers, json={"notes": "hack"}
        ).status_code == 403

    # 5. Empresa B no ve ni puede tocar clientes ni equipos de Empresa A
    tc_b, headers_b, body_b = _register_and_verify(
        "Equip Co B", "Nora B", "nora@equipb.example", "EquipPass123!"
    )
    try:
        assert tc_b.get("/api/clients").json()["items"] == []
        assert tc_b.get("/api/equipment").json()["items"] == []
        assert tc_b.get(f"/api/clients/{cli['id']}").status_code == 404
        assert tc_b.get(f"/api/equipment/{equip['id']}").status_code == 404

        # Empresa B no puede asignar su equipo a un cliente de Empresa A
        bad = tc_b.post(
            "/api/equipment",
            headers=headers_b,
            json={"client_id": cli["id"], "name": "Hack", "kind": "laptop"},
        )
        assert bad.status_code == 404

        # Empresa B crea su propio cliente y equipo
        cli_b = tc_b.post(
            "/api/clients",
            headers=headers_b,
            json={"name": "Cliente Propio B"},
        ).json()["client"]
        eq_b = tc_b.post(
            "/api/equipment",
            headers=headers_b,
            json={"client_id": cli_b["id"], "name": "ThinkPad B", "kind": "laptop"},
        )
        assert eq_b.status_code == 201
        eq_b_id = eq_b.json()["equipment"]["id"]

        export = json.loads(tc_b.get("/api/admin/export").content.decode("utf-8"))
        assert len(export["equipment"]) == 1
        assert export["equipment"][0]["id"] == eq_b_id
    finally:
        tc_b.close()

    # 6. Superadmin puede eliminar Empresa B aunque tenga equipamiento
    assert client.delete(
        f"/api/platform/companies/{body_b['company']['id']}", headers=admin_headers
    ).status_code == 200

    # 7. Admin edita y borra el equipo de Empresa A
    upd = client.patch(
        f"/api/equipment/{equip['id']}",
        headers=admin_headers,
        json={"status": "in_repair", "notes": "Cabezal dañado"},
    )
    assert upd.status_code == 200
    assert upd.json()["equipment"]["status"] == "in_repair"
    assert client.delete(f"/api/equipment/{equip['id']}", headers=admin_headers).status_code == 200


def test_prontofix_id_normalization_and_ticket_exposure(client):
    headers = login(client, "admin")
    cli = client.post(
        "/api/clients", headers=headers, json={"name": "Estudio ProntoFix"}
    ).json()["client"]

    # ID inválido (no tiene 9 dígitos) -> 422
    bad = client.post(
        "/api/equipment",
        headers=headers,
        json={"client_id": cli["id"], "name": "PC", "kind": "desktop", "prontofix_id": "12345"},
    )
    assert bad.status_code == 422

    # ID válido con 9 dígitos -> normalizado "123 456 789"
    created = client.post(
        "/api/equipment",
        headers=headers,
        json={
            "client_id": cli["id"],
            "name": "PC Recepción",
            "kind": "desktop",
            "prontofix_id": "123-456-789",
        },
    )
    assert created.status_code == 201, created.text
    eq = created.json()["equipment"]
    assert eq["prontofix_id"] == "123 456 789"

    # Ficha del cliente expone prontofix_id
    detail_cli = client.get(f"/api/clients/{cli['id']}").json()
    assert detail_cli["equipment"][0]["prontofix_id"] == "123 456 789"

    # Ticket vinculado expone equipment.prontofix_id
    tk = client.post(
        "/api/tickets",
        headers=headers,
        json={
            "client_id": cli["id"],
            "equipment_id": eq["id"],
            "subject": "Soporte remoto",
            "description": "Conectar con ProntoFix.",
        },
    )
    assert tk.status_code == 201, tk.text
    assert tk.json()["equipment"]["prontofix_id"] == "123 456 789"

    # Limpieza
    assert client.delete(f"/api/clients/{cli['id']}", headers=headers).status_code == 200


def test_equipment_write_requires_staff(client):
    """El portal (requester) solo puede LEER equipos: crear/editar/borrar es de staff."""
    a_headers = login(client, "admin")
    listing = client.get("/api/equipment", headers=a_headers)
    assert listing.status_code == 200
    items = listing.json()["items"]

    with TestClient(app) as tc_req:
        r_headers = login(tc_req, "requester")

        create = tc_req.post("/api/equipment", headers=r_headers, json={"name": "No debería crearse"})
        assert create.status_code == 403, create.text

        if items:
            eid = items[0]["id"]
            patch = tc_req.patch(f"/api/equipment/{eid}", headers=r_headers, json={"notes": "hacked"})
            assert patch.status_code == 403, patch.text
            delete = tc_req.delete(f"/api/equipment/{eid}", headers=r_headers)
            assert delete.status_code == 403, delete.text
