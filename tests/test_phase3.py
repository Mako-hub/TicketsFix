"""Phase 3 audit coverage: rate limit, Origin guard, SLA breach, upload limits, backup/restore."""

from __future__ import annotations

import os
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app import config, security, sla
from app.db import connect
from tests.conftest import DEMO, login, new_ticket

ROOT = Path(__file__).resolve().parent.parent


def test_login_rate_limit_429(client):
    """8 fallos de login bloquean el 9.º con 429; otra IP sigue pudiendo intentar."""
    email = DEMO["agent"][0]
    attacker = {"X-Forwarded-For": "10.200.0.42"}

    for _ in range(8):
        resp = client.post(
            "/api/auth/login",
            headers=attacker,
            json={"email": email, "password": "WrongPassword999!"},
        )
        assert resp.status_code == 401, resp.text

    blocked = client.post(
        "/api/auth/login",
        headers=attacker,
        json={"email": email, "password": "WrongPassword999!"},
    )
    assert blocked.status_code == 429, blocked.text

    other_ip = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": "10.200.0.43"},
        json={"email": email, "password": "WrongPassword999!"},
    )
    assert other_ip.status_code == 401


def test_origin_mismatch_rejected(client):
    """POST con Origin ajeno u Origin: null debe ser rechazado con 403."""
    bad_origin = client.post(
        "/api/auth/login",
        headers={"Origin": "https://evil.example"},
        json={"email": "nobody@example.com", "password": "Password123!"},
    )
    assert bad_origin.status_code == 403

    null_origin = client.post(
        "/api/auth/login",
        headers={"Origin": "null"},
        json={"email": "nobody@example.com", "password": "Password123!"},
    )
    assert null_origin.status_code == 403


def test_sla_breach_and_overdue_view(client):
    """Unit de sla.state_for + API ?view=overdue devuelve tickets vencidos como breached."""
    t0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    due = t0 + timedelta(hours=10)

    assert sla.state_for(None, None, t0, t0) == "none"
    assert sla.state_for(due, None, t0 + timedelta(hours=5), t0) == "on_track"
    assert sla.state_for(due, None, t0 + timedelta(hours=9), t0) == "at_risk"
    assert sla.state_for(due, None, t0 + timedelta(hours=11), t0) == "breached"
    assert sla.state_for(due, t0 + timedelta(hours=8), t0 + timedelta(hours=20), t0) == "met"
    assert sla.state_for(due, t0 + timedelta(hours=12), t0 + timedelta(hours=20), t0) == "breached"

    headers = login(client, "agent")
    ticket = new_ticket(client, headers, subject="Ticket SLA vencido QA", priority="high")
    tid = ticket["id"]

    past_created = security.iso(security.utcnow() - timedelta(days=3))
    past_due = security.iso(security.utcnow() - timedelta(hours=6))
    conn = connect()
    try:
        with conn:
            conn.execute(
                "UPDATE tickets SET created_at = ?, response_due_at = ?, resolution_due_at = ? "
                "WHERE id = ?",
                (past_created, past_due, past_due, tid),
            )
    finally:
        conn.close()

    resp = client.get("/api/tickets?view=overdue&per_page=100", headers=headers)
    assert resp.status_code == 200, resp.text
    found = [item for item in resp.json()["items"] if item["id"] == tid]
    assert found, "El ticket vencido debería aparecer en ?view=overdue"
    assert found[0]["sla"]["resolution"]["state"] == "breached"
    assert found[0]["sla"]["overall"] == "breached"


def test_attachment_limits_413_and_max_five_files(client, monkeypatch):
    """Superar MAX_UPLOAD_BYTES devuelve 413; subir más de 5 archivos devuelve 400."""
    headers = login(client, "agent")
    ticket = new_ticket(client, headers, subject="Prueba límites de adjuntos")
    tid = ticket["id"]

    # 6 archivos en un solo request -> 400
    six_files = [
        ("files", (f"nota_{i}.txt", b"hola", "text/plain"))
        for i in range(6)
    ]
    too_many = client.post(f"/api/tickets/{tid}/attachments", headers=headers, files=six_files)
    assert too_many.status_code == 400, too_many.text

    # Archivo mayor al límite -> 413
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 1024)
    oversize = client.post(
        f"/api/tickets/{tid}/attachments",
        headers=headers,
        files=[("files", ("grande.txt", b"x" * 2048, "text/plain"))],
    )
    assert oversize.status_code == 413, oversize.text


def test_backup_and_restore_roundtrip(tmp_path):
    """backup.sh falla si falta DB, verifica integrity_check y restore.sh recupera WAL."""
    data_dir = tmp_path / "data"
    backup_dir = tmp_path / "backups"
    data_dir.mkdir()

    env = {
        **os.environ,
        "TF_DATA_DIR": str(data_dir),
        "TF_BACKUP_DIR": str(backup_dir),
        "SKIP_SYSTEMD": "1",
    }

    # 1. Sin tickets.db, backup.sh debe fallar (nunca éxito silencioso)
    missing = subprocess.run(
        ["bash", str(ROOT / "deploy/backup.sh")],
        env=env,
        capture_output=True,
        text=True,
    )
    assert missing.returncode != 0

    # 2. Crear una DB real en WAL con el esquema completo y datos
    db_path = data_dir / "tickets.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    with conn:
        conn.execute(
            "INSERT INTO companies (id, name, slug, created_at) VALUES (1, 'TestCo', 'testco', '2026-01-01T00:00:00Z')"
        )
        conn.execute(
            "INSERT INTO users (id, company_id, email, name, password_hash, role, created_at) "
            "VALUES (1, 1, 'a@test.co', 'Ana', 'hash', 'admin', '2026-01-01T00:00:00Z')"
        )
        conn.execute(
            "INSERT INTO clients (id, company_id, name, created_at, updated_at) "
            "VALUES (1, 1, 'Cliente Uno', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"
        )
    conn.close()

    # 3. Backup verificado
    ok = subprocess.run(
        ["bash", str(ROOT / "deploy/backup.sh")],
        env=env,
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stderr
    archives = list(backup_dir.glob("tickets-*.db.gz"))
    assert len(archives) == 1

    # 4. Borrar DB y plantar un -wal basura para asegurar que restore.sh lo limpia
    db_path.unlink()
    (data_dir / "tickets.db-wal").write_bytes(b"basura-wal-vieja")
    (data_dir / "tickets.db-shm").write_bytes(b"basura-shm-vieja")

    # 5. Restaurar y comprobar integridad, FK y filas exactas
    restored = subprocess.run(
        ["bash", str(ROOT / "deploy/restore.sh"), str(archives[0])],
        env=env,
        capture_output=True,
        text=True,
    )
    assert restored.returncode == 0, restored.stderr
    assert "users=1" in restored.stdout
    assert "clients=1" in restored.stdout

    check = sqlite3.connect(str(db_path))
    try:
        assert check.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert check.execute("PRAGMA foreign_key_check").fetchall() == []
        assert check.execute("SELECT name FROM clients WHERE id = 1").fetchone()[0] == "Cliente Uno"
    finally:
        check.close()
