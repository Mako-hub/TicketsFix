"""Tests for the Equipment module: CRUD, permissions, multi-tenant isolation and cascade delete."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import login
from tests.test_multitenant import _register_and_verify


def test_equipment_crud_permissions_and_isolation(client):
    admin_headers = login(client, "admin")
    users_a = client.get("/api/users").json()["items"]
    agent_a_id = next(u["id"] for u in users_a if u["role"] == "agent")

    # Admin crea un equipo asignado a un agente de su empresa.
    created = client.post(
        "/api/equipment",
        headers=admin_headers,
        json={
            "name": "MacBook Pro & Dock",
            "serial_number": "SN-001",
            "category": "Laptop",
            "status": "active",
            "assigned_to": agent_a_id,
            "purchase_date": "2026-01-15",
            "warranty_until": "2029-01-15",
            "notes": "Equipo principal",
        },
    )
    assert created.status_code == 201, created.text
    equip = created.json()["equipment"]
    assert equip["name"] == "MacBook Pro & Dock"
    assert equip["assigned_to"] == agent_a_id

    # Agente puede listar y consultar, pero NO crear/editar/borrar.
    with TestClient(app) as tc_agent:
        ag_headers = login(tc_agent, "agent")
        assert tc_agent.get("/api/equipment").status_code == 200
        assert tc_agent.get(f"/api/equipment/{equip['id']}").status_code == 200
        assert tc_agent.post(
            "/api/equipment", headers=ag_headers, json={"name": "No permitido"}
        ).status_code == 403
        assert tc_agent.patch(
            f"/api/equipment/{equip['id']}", headers=ag_headers, json={"status": "lost"}
        ).status_code == 403
        assert tc_agent.delete(
            f"/api/equipment/{equip['id']}", headers=ag_headers
        ).status_code == 403

    # Solicitante no puede acceder al módulo.
    with TestClient(app) as tc_req:
        login(tc_req, "requester")
        assert tc_req.get("/api/equipment").status_code == 403

    # Empresa B no ve ni puede tocar el equipamiento de Empresa A ni asignar usuarios de A.
    tc_b, headers_b, body_b = _register_and_verify(
        "Equip Co B", "Nora B", "nora@equipb.example", "EquipPass123!"
    )
    try:
        assert tc_b.get("/api/equipment").json()["items"] == []
        assert tc_b.get(f"/api/equipment/{equip['id']}").status_code == 404
        assert tc_b.patch(
            f"/api/equipment/{equip['id']}", headers=headers_b, json={"status": "lost"}
        ).status_code == 404
        assert tc_b.delete(f"/api/equipment/{equip['id']}", headers=headers_b).status_code == 404
        assert tc_b.post(
            "/api/equipment",
            headers=headers_b,
            json={"name": "Usuario ajeno", "assigned_to": agent_a_id},
        ).status_code == 400

        # Empresa B crea su propio equipo, verifica exportación JSON y borrado de empresa.
        eq_b = tc_b.post(
            "/api/equipment",
            headers=headers_b,
            json={"name": "ThinkPad B", "serial_number": "SN-B1", "status": "in_repair"},
        )
        assert eq_b.status_code == 201
        eq_b_id = eq_b.json()["equipment"]["id"]

        export = json.loads(tc_b.get("/api/admin/export").content.decode("utf-8"))
        assert len(export["equipment"]) == 1
        assert export["equipment"][0]["id"] == eq_b_id
    finally:
        tc_b.close()

    # Superadmin puede eliminar Empresa B aunque tenga equipamiento (sin error de FK).
    assert client.delete(
        f"/api/platform/companies/{body_b['company']['id']}", headers=admin_headers
    ).status_code == 200

    # Admin edita y borra el equipo de Empresa A.
    upd = client.patch(
        f"/api/equipment/{equip['id']}",
        headers=admin_headers,
        json={"status": "in_repair", "assigned_to": None},
    )
    assert upd.status_code == 200
    assert upd.json()["equipment"]["status"] == "in_repair"
    assert upd.json()["equipment"]["assigned_to"] is None
    assert client.delete(f"/api/equipment/{equip['id']}", headers=admin_headers).status_code == 200
