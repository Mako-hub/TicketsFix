"""Empresas (tenants): creación, identificación y datos iniciales.

El aislamiento real vive en las consultas: cada empresa solo puede leer y
escribir filas con su propio ``company_id``. Este módulo centraliza el alta de
una empresa para que todas nazcan con categorías, SLA y ajustes utilizables.
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata

from app import config, i18n
from app.security import now_iso

DEFAULT_CATEGORIES = i18n.DEFAULT_CATEGORIES["es"]
DEFAULT_POLICIES = i18n.DEFAULT_POLICIES["es"]


def slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name or "")
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return slug[:48] or "empresa"


def unique_slug(conn: sqlite3.Connection, name: str) -> str:
    base = slugify(name)
    slug = base
    counter = 2
    while conn.execute("SELECT 1 FROM companies WHERE slug = ?", (slug,)).fetchone():
        slug = f"{base}-{counter}"
        counter += 1
        if counter > 999:
            from app.security import new_token

            slug = f"{base}-{new_token()[:6].lower()}"
            break
    return slug


def create_company(
    conn: sqlite3.Connection, name: str, *, is_active: bool = True
) -> sqlite3.Row:
    name = " ".join(str(name or "").split())[:80]
    if len(name) < 2:
        raise ValueError("El nombre de la empresa necesita al menos 2 caracteres")
    cur = conn.execute(
        "INSERT INTO companies (name, slug, is_active, created_at) VALUES (?, ?, ?, ?)",
        (name, unique_slug(conn, name), 1 if is_active else 0, now_iso()),
    )
    return conn.execute("SELECT * FROM companies WHERE id = ?", (cur.lastrowid,)).fetchone()


def seed_defaults(
    conn: sqlite3.Connection,
    company_id: int,
    name: str,
    support_email: str | None = None,
    lang: str = "es",
) -> None:
    """Crea ajustes, categorías y SLA iniciales si la empresa aún no los tiene."""
    code = i18n.pick_lang(explicit=lang)
    categories = i18n.DEFAULT_CATEGORIES.get(code, DEFAULT_CATEGORIES)
    policies = i18n.DEFAULT_POLICIES.get(code, DEFAULT_POLICIES)
    settings = {
        "site_name": name,
        "support_email": support_email or config.SUPPORT_EMAIL,
        "auto_assign": "0",
        "email_notifications": "1",
        "allow_client_signup": "1",
    }
    for key, value in settings.items():
        conn.execute(
            "INSERT INTO settings (company_id, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT(company_id, key) DO NOTHING",
            (company_id, key, value),
        )

    has_categories = conn.execute(
        "SELECT COUNT(*) FROM categories WHERE company_id = ?", (company_id,)
    ).fetchone()[0]
    if not has_categories:
        created = now_iso()
        for cat_name, description, color, order in categories:
            conn.execute(
                "INSERT INTO categories (company_id, name, description, color, sort_order, "
                "is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                (company_id, cat_name, description, color, order, created),
            )

    has_policies = conn.execute(
        "SELECT COUNT(*) FROM sla_policies WHERE company_id = ?", (company_id,)
    ).fetchone()[0]
    if not has_policies:
        created = now_iso()
        for priority, (policy_name, first, resolution) in policies.items():
            conn.execute(
                "INSERT INTO sla_policies (company_id, priority, name, "
                "first_response_minutes, resolution_minutes, is_active, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 1, ?)",
                (company_id, priority, policy_name, first, resolution, created),
            )


def company_json(row: sqlite3.Row | dict | None) -> dict | None:
    if row is None:
        return None
    data = dict(row)
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "slug": data.get("slug"),
        "is_active": bool(data.get("is_active", 1)),
    }


def next_ticket_ref(conn: sqlite3.Connection, company_id: int) -> str:
    """Genera la siguiente referencia TCK-00001 independiente para esta empresa."""
    conn.execute(
        "UPDATE companies SET ticket_seq = ticket_seq + 1 WHERE id = ?",
        (company_id,),
    )
    seq = int(
        conn.execute("SELECT ticket_seq FROM companies WHERE id = ?", (company_id,)).fetchone()[0]
    )
    return f"TCK-{seq:05d}"


def next_equipment_tag(conn: sqlite3.Connection, company_id: int) -> str:
    """Genera la siguiente etiqueta EQ-00001 independiente para esta empresa."""
    conn.execute(
        "UPDATE companies SET equipment_seq = equipment_seq + 1 WHERE id = ?",
        (company_id,),
    )
    seq = int(
        conn.execute(
            "SELECT equipment_seq FROM companies WHERE id = ?", (company_id,)
        ).fetchone()[0]
    )
    return f"EQ-{seq:05d}"


def first_company_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM companies ORDER BY id LIMIT 1").fetchone()
    if row is None:
        company = create_company(conn, config.DEFAULT_COMPANY_NAME)
        seed_defaults(conn, int(company["id"]), company["name"])
        return int(company["id"])
    return int(row["id"])
