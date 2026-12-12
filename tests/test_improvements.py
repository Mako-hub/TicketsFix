"""Tests for all 5 SaaS improvements: per-company refs, ticket emails, invites, join portal, exports."""

from __future__ import annotations

import json
import re

from fastapi.testclient import TestClient

from app.db import connect
from app.main import app
from tests.test_multitenant import _register_and_verify


def test_per_company_refs_emails_and_toggle(client):
    tc, headers, body = _register_and_verify(
        "Helvetia IT", "Marco Rossi", "marco@helvetia.example", "Helvetia123!"
    )
    try:
        # 1. Primer ticket de empresa nueva SIEMPRE empieza en TCK-00001.
        t1 = tc.post(
            "/api/tickets",
            headers={**headers, "Accept-Language": "de-CH"},
            json={
                "subject": "=SUM(1,2) Test CSV",
                "description": "Beschreibung auf Deutsch.",
                "priority": "high",
            },
        )
        assert t1.status_code == 201, t1.text
        ticket1 = t1.json()
        assert ticket1["ref"] == "TCK-00001"

        t2 = tc.post(
            "/api/tickets",
            headers=headers,
            json={"subject": "Segundo ticket", "description": "Detalle"},
        )
        assert t2.status_code == 201
        assert t2.json()["ref"] == "TCK-00002"

        # 2. Cambio de estado en alemán usa "In Bearbeitung", nunca el código técnico "in_progress".
        upd = tc.patch(
            f"/api/tickets/{ticket1['id']}",
            headers={**headers, "Accept-Language": "de-CH"},
            json={"status": "in_progress"},
        )
        assert upd.status_code == 200

        conn = connect()
        try:
            mail = conn.execute(
                "SELECT subject, body FROM email_outbox WHERE company_id = ? "
                "ORDER BY id DESC LIMIT 1",
                (body["company"]["id"],),
            ).fetchone()
        finally:
            conn.close()
        assert mail is not None
        assert "In Bearbeitung" in mail["subject"]
        assert "in_progress" not in mail["body"]

        # 3. Apagar email_notifications evita encolar nuevos correos de tickets.
        off = tc.put(
            "/api/settings",
            headers=headers,
            json={
                "site_name": "Helvetia IT",
                "support_email": "marco@helvetia.example",
                "auto_assign": False,
                "email_notifications": False,
            },
        )
        assert off.status_code == 200
        assert off.json()["settings"]["email_notifications"] is False

        before_cnt = len(tc.get("/api/admin/outbox?limit=100").json()["items"])
        t3 = tc.post(
            "/api/tickets",
            headers=headers,
            json={"subject": "Sin correo", "description": "No debe encolar email"},
        )
        assert t3.status_code == 201
        assert t3.json()["ref"] == "TCK-00003"
        after_cnt = len(tc.get("/api/admin/outbox?limit=100").json()["items"])
        assert after_cnt == before_cnt

        # 4. Exportación CSV: UTF-8 BOM, protección contra fórmulas y aislamiento por empresa.
        csv_res = tc.get("/api/tickets/export.csv")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        text = csv_res.content.decode("utf-8")
        assert text.startswith("\ufeff")
        assert "'=SUM(1,2) Test CSV" in text
        assert "TCK-00001" in text
        assert "TCK-00003" in text
        # No debe incluir tickets de la empresa demo (Company 1).
        assert "SSO" not in text

        # 5. Exportación JSON de datos de empresa (portabilidad LPD/RGPD) sin password_hash.
        exp_res = tc.get("/api/admin/export")
        assert exp_res.status_code == 200
        bundle = json.loads(exp_res.content.decode("utf-8"))
        assert bundle["company"]["id"] == body["company"]["id"]
        assert len(bundle["tickets"]) == 3
        assert len(bundle["users"]) == 1
        assert "password_hash" not in json.dumps(bundle)
    finally:
        tc.close()


def test_passwordless_invite_and_company_join_portal(client):
    tc_admin, headers_admin, body_admin = _register_and_verify(
        "Alpen Studio", "Clara Alpen", "clara@alpen.example", "AlpenPass123!"
    )
    slug = body_admin["company"]["slug"]
    company_id = body_admin["company"]["id"]
    try:
        # 1. Admin invita a un agente SIN poner contraseña -> recibe enlace de invitación.
        inv = tc_admin.post(
            "/api/users",
            headers={**headers_admin, "Accept-Language": "fr-CH"},
            json={
                "name": "Luc Agent",
                "email": "luc@alpen.example",
                "role": "agent",
                "title": "Support N1",
            },
        )
        assert inv.status_code == 201, inv.text
        assert inv.json()["invited_by_link"] is True

        conn = connect()
        try:
            mail = conn.execute(
                "SELECT subject, body FROM email_outbox WHERE to_email = ? ORDER BY id DESC LIMIT 1",
                ("luc@alpen.example",),
            ).fetchone()
        finally:
            conn.close()
        assert mail is not None
        assert "Invitation" in mail["subject"]
        match = re.search(r"/#/reset\?token=([A-Za-z0-9_-]+)", mail["body"])
        assert match, mail["body"]
        invite_token = match.group(1)

        # El invitado define su propia clave y entra como agente de Alpen Studio.
        with TestClient(app) as tc_agent:
            assert tc_agent.post(
                "/api/auth/reset",
                json={"token": invite_token, "password": "LucOwnPassword123!"},
            ).status_code == 200
            logged = tc_agent.post(
                "/api/auth/login",
                json={"email": "luc@alpen.example", "password": "LucOwnPassword123!"},
            )
            assert logged.status_code == 200
            assert logged.json()["user"]["role"] == "agent"
            assert logged.json()["company"]["id"] == company_id

        # 2. Portal público de clientes (#/join/<slug>).
        pub = tc_admin.get(f"/api/public/companies/{slug}")
        assert pub.status_code == 200
        assert pub.json()["name"] == "Alpen Studio"
        assert pub.json()["allow_client_signup"] is True

        with TestClient(app) as tc_client:
            joined = tc_client.post(
                f"/api/auth/join/{slug}",
                headers={"Accept-Language": "it-CH"},
                json={
                    "name": "Paolo Cliente",
                    "email": "paolo@cliente.example",
                    "password": "PaoloPass123!",
                },
            )
            assert joined.status_code == 201, joined.text
            assert joined.json()["company"]["id"] == company_id

            # Verificar correo y entrar como requester dentro de Alpen Studio.
            conn = connect()
            try:
                vmail = conn.execute(
                    "SELECT body FROM email_outbox WHERE to_email = ? ORDER BY id DESC LIMIT 1",
                    ("paolo@cliente.example",),
                ).fetchone()
            finally:
                conn.close()
            vm = re.search(r"/api/auth/verify\?token=([A-Za-z0-9_-]+)", vmail["body"])
            assert vm
            assert tc_client.get(f"/api/auth/verify?token={vm.group(1)}").status_code == 200

            clog = tc_client.post(
                "/api/auth/login",
                json={"email": "paolo@cliente.example", "password": "PaoloPass123!"},
            )
            assert clog.status_code == 200
            assert clog.json()["user"]["role"] == "requester"
            assert clog.json()["company"]["id"] == company_id

        # 3. Si el admin desactiva allow_client_signup, el portal rechaza nuevos registros (403).
        assert tc_admin.put(
            "/api/settings",
            headers=headers_admin,
            json={
                "site_name": "Alpen Studio",
                "support_email": "clara@alpen.example",
                "auto_assign": False,
                "allow_client_signup": False,
            },
        ).status_code == 200
        assert tc_admin.get(f"/api/public/companies/{slug}").json()["allow_client_signup"] is False

        with TestClient(app) as tc_blocked:
            denied = tc_blocked.post(
                f"/api/auth/join/{slug}",
                json={
                    "name": "Otro Cliente",
                    "email": "otro@cliente.example",
                    "password": "OtroPass123!",
                },
            )
            assert denied.status_code == 403
    finally:
        tc_admin.close()
