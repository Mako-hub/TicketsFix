#!/usr/bin/env python3
"""Crea el primer administrador (superadmin) de TicketsFix sin datos de demostración.

Uso:
    TF_DATA_DIR=/var/lib/ticketsfix python3 deploy/create_admin.py \
        --email admin@makotech.ch --name "Ana" --password "una-clave-larga"

Devuelve 0 si lo crea, 2 si el email ya existe (no modifica nada).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.db import connect, init_db  # noqa: E402
from app.security import hash_password, now_iso  # noqa: E402
from app.services import tenants  # noqa: E402

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def main() -> int:
    parser = argparse.ArgumentParser(description="Crea un administrador de TicketsFix.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument(
        "--company",
        default=config.DEFAULT_COMPANY_NAME,
        help="Nombre de la empresa inicial.",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("TF_ADMIN_PASSWORD", ""),
        help="También se puede pasar en TF_ADMIN_PASSWORD (evita verla en ps).",
    )
    args = parser.parse_args()

    email = args.email.strip().lower()
    name = args.name.strip()
    company_name = args.company.strip() or config.DEFAULT_COMPANY_NAME
    password = args.password

    if not EMAIL_RE.match(email):
        print(f"Email no válido: {email}", file=sys.stderr)
        return 1
    if len(name) < 2:
        print("El nombre necesita al menos 2 caracteres.", file=sys.stderr)
        return 1
    if len(password) < 8:
        print("La contraseña necesita al menos 8 caracteres.", file=sys.stderr)
        return 1

    init_db(seed=False)

    conn = connect()
    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            print(f"El usuario {email} ya existe (id {existing['id']}). No se modifica.")
            return 2

        with conn:
            company_row = conn.execute("SELECT id, name FROM companies ORDER BY id LIMIT 1").fetchone()
            if company_row is None:
                company_row = tenants.create_company(conn, company_name)
            company_id = int(company_row["id"])
            tenants.seed_defaults(conn, company_id, company_row["name"], support_email=email)
            cur = conn.execute(
                "INSERT INTO users (company_id, email, name, password_hash, role, title, "
                "avatar_color, is_active, is_superadmin, email_verified, created_at) "
                "VALUES (?, ?, ?, ?, 'admin', ?, ?, 1, 1, 1, ?)",
                (
                    company_id,
                    email,
                    name,
                    hash_password(password),
                    "Administrador",
                    "#6366f1",
                    now_iso(),
                ),
            )
        print(f"Administrador creado: {email} (id {cur.lastrowid}, empresa #{company_id})")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
