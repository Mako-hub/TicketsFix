"""SQLite access helpers and schema migrations."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from app import config

logger = logging.getLogger("ticketsfix.db")


def connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or config.DB_PATH), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


# Configuración global de la plataforma (company_id = 0). Cada empresa tiene
# su propia copia de estos valores en la tabla settings.
DEFAULT_SETTINGS = {
    "site_name": config.APP_NAME,
    "support_email": config.SUPPORT_EMAIL,
    "auto_assign": "0",
    "registration_open": "1" if config.REGISTRATION_OPEN else "0",
}


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _table_sql(conn: sqlite3.Connection, table: str) -> str:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return (row["sql"] or "") if row else ""


def _add_column(
    conn: sqlite3.Connection, table: str, column: str, definition: str
) -> bool:
    if column in _columns(conn, table):
        return False
    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    return True


def _default_company(conn: sqlite3.Connection) -> int:
    """Devuelve la empresa existente o crea la empresa inicial de la instalación."""
    from app.security import now_iso
    from app.services.tenants import slugify

    row = conn.execute("SELECT id FROM companies ORDER BY id LIMIT 1").fetchone()
    if row is not None:
        return int(row["id"])

    name = config.DEFAULT_COMPANY_NAME
    cur = conn.execute(
        "INSERT INTO companies (name, slug, is_active, created_at) VALUES (?, ?, 1, ?)",
        (name, slugify(name), now_iso()),
    )
    return int(cur.lastrowid)


def _rebuild_categories(conn: sqlite3.Connection, company_id: int) -> None:
    """Reconstruye categories para cambiar UNIQUE(name) -> UNIQUE(company_id, name)."""
    cols = _columns(conn, "categories")
    has_cid = "company_id" in cols
    conn.execute("DROP TABLE IF EXISTS categories_new")
    conn.execute(
        "CREATE TABLE categories_new ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " company_id INTEGER NOT NULL REFERENCES companies(id),"
        " name TEXT NOT NULL,"
        " description TEXT,"
        " color TEXT NOT NULL DEFAULT '#64748b',"
        " sort_order INTEGER NOT NULL DEFAULT 0,"
        " is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),"
        " created_at TEXT NOT NULL,"
        " UNIQUE (company_id, name))"
    )
    if has_cid:
        conn.execute(
            "INSERT INTO categories_new (id, company_id, name, description, color, sort_order, "
            "is_active, created_at) "
            "SELECT id, company_id, name, description, color, sort_order, is_active, created_at "
            "FROM categories"
        )
    else:
        conn.execute(
            "INSERT INTO categories_new (id, company_id, name, description, color, sort_order, "
            "is_active, created_at) "
            "SELECT id, ?, name, description, color, sort_order, is_active, created_at "
            "FROM categories",
            (company_id,),
        )
    conn.execute("DROP TABLE categories")
    conn.execute("ALTER TABLE categories_new RENAME TO categories")


def _rebuild_sla_policies(conn: sqlite3.Connection, company_id: int) -> None:
    """Reconstruye sla_policies para cambiar UNIQUE(priority) -> UNIQUE(company_id, priority)."""
    cols = _columns(conn, "sla_policies")
    has_cid = "company_id" in cols
    conn.execute("DROP TABLE IF EXISTS sla_policies_new")
    conn.execute(
        "CREATE TABLE sla_policies_new ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " company_id INTEGER NOT NULL REFERENCES companies(id),"
        " priority TEXT NOT NULL CHECK (priority IN ('low', 'normal', 'high', 'urgent')),"
        " name TEXT NOT NULL,"
        " first_response_minutes INTEGER NOT NULL,"
        " resolution_minutes INTEGER NOT NULL,"
        " is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),"
        " updated_at TEXT NOT NULL,"
        " UNIQUE (company_id, priority))"
    )
    if has_cid:
        conn.execute(
            "INSERT INTO sla_policies_new (id, company_id, priority, name, first_response_minutes, "
            "resolution_minutes, is_active, updated_at) "
            "SELECT id, company_id, priority, name, first_response_minutes, resolution_minutes, "
            "is_active, updated_at FROM sla_policies"
        )
    else:
        conn.execute(
            "INSERT INTO sla_policies_new (id, company_id, priority, name, first_response_minutes, "
            "resolution_minutes, is_active, updated_at) "
            "SELECT id, ?, priority, name, first_response_minutes, resolution_minutes, "
            "is_active, updated_at FROM sla_policies",
            (company_id,),
        )
    conn.execute("DROP TABLE sla_policies")
    conn.execute("ALTER TABLE sla_policies_new RENAME TO sla_policies")


def _rebuild_tickets(conn: sqlite3.Connection, company_id: int) -> None:
    """Reconstruye tickets para cambiar UNIQUE(ref) -> UNIQUE(company_id, ref)."""
    cols = _columns(conn, "tickets")
    has_cid = "company_id" in cols
    has_client = "client_id" in cols
    has_equip = "equipment_id" in cols
    conn.execute("DROP TABLE IF EXISTS tickets_new")
    conn.execute(
        "CREATE TABLE tickets_new ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " company_id INTEGER NOT NULL REFERENCES companies(id),"
        " ref TEXT NOT NULL,"
        " subject TEXT NOT NULL,"
        " description TEXT NOT NULL,"
        " status TEXT NOT NULL DEFAULT 'open'"
        "   CHECK (status IN ('open', 'in_progress', 'waiting', 'resolved', 'closed')),"
        " priority TEXT NOT NULL DEFAULT 'normal'"
        "   CHECK (priority IN ('low', 'normal', 'high', 'urgent')),"
        " source TEXT NOT NULL DEFAULT 'web'"
        "   CHECK (source IN ('web', 'email', 'phone', 'chat')),"
        " category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,"
        " requester_id INTEGER NOT NULL REFERENCES users(id),"
        " assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,"
        " client_id INTEGER REFERENCES clients(id) ON DELETE SET NULL,"
        " equipment_id INTEGER REFERENCES equipment(id) ON DELETE SET NULL,"
        " created_at TEXT NOT NULL,"
        " updated_at TEXT NOT NULL,"
        " last_activity_at TEXT NOT NULL,"
        " first_response_at TEXT,"
        " resolved_at TEXT,"
        " closed_at TEXT,"
        " response_due_at TEXT,"
        " resolution_due_at TEXT,"
        " tags_cache TEXT NOT NULL DEFAULT '[]',"
        " UNIQUE (company_id, ref))"
    )
    select_cid = "company_id" if has_cid else "?"
    select_client = "client_id" if has_client else "NULL"
    select_equip = "equipment_id" if has_equip else "NULL"
    params = () if has_cid else (company_id,)
    conn.execute(
        "INSERT INTO tickets_new ("
        " id, company_id, ref, subject, description, status, priority, source,"
        " category_id, requester_id, assignee_id, client_id, equipment_id,"
        " created_at, updated_at, last_activity_at,"
        " first_response_at, resolved_at, closed_at, response_due_at, resolution_due_at, tags_cache"
        ") SELECT "
        f" id, {select_cid}, ref, subject, description, status, priority, source,"
        f" category_id, requester_id, assignee_id, {select_client}, {select_equip},"
        " created_at, updated_at, last_activity_at,"
        " first_response_at, resolved_at, closed_at, response_due_at, resolution_due_at, tags_cache"
        " FROM tickets",
        params,
    )
    conn.execute("DROP TABLE tickets")
    conn.execute("ALTER TABLE tickets_new RENAME TO tickets")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_priority ON tickets(priority)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_assignee ON tickets(assignee_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_requester ON tickets(requester_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_activity ON tickets(last_activity_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets(category_id)")


def _migrate(conn: sqlite3.Connection) -> None:
    """Migra bases de datos antiguas a multiempresa sin perder datos (idempotente)."""
    from app.security import now_iso
    from app.services import tenants

    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS companies ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " name TEXT NOT NULL,"
            " slug TEXT NOT NULL UNIQUE,"
            " is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),"
            " ticket_seq INTEGER NOT NULL DEFAULT 0,"
            " created_at TEXT NOT NULL)"
        )
        _add_column(conn, "companies", "ticket_seq", "INTEGER NOT NULL DEFAULT 0")
        company_id = _default_company(conn)

        # ---- users --------------------------------------------------------
        _add_column(conn, "users", "email_verified", "INTEGER NOT NULL DEFAULT 1")
        users_added = _add_column(conn, "users", "company_id", "INTEGER NOT NULL DEFAULT 1")
        if users_added:
            conn.execute("UPDATE users SET company_id = ?", (company_id,))
        _add_column(
            conn,
            "users",
            "is_superadmin",
            "INTEGER NOT NULL DEFAULT 0 CHECK (is_superadmin IN (0, 1))",
        )

        if conn.execute("SELECT COUNT(*) FROM users WHERE is_superadmin = 1").fetchone()[0] == 0:
            first_admin = conn.execute(
                "SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1"
            ).fetchone()
            if first_admin is not None:
                conn.execute(
                    "UPDATE users SET is_superadmin = 1 WHERE id = ?", (first_admin["id"],)
                )

        # ---- tickets y outbox --------------------------------------------
        tickets_sql = _table_sql(conn, "tickets")
        if (
            "UNIQUE (company_id, ref)" not in tickets_sql
            and "UNIQUE(company_id, ref)" not in tickets_sql
        ):
            _rebuild_tickets(conn, company_id)

        outbox_added = _add_column(conn, "email_outbox", "company_id", "INTEGER")
        if outbox_added:
            conn.execute("UPDATE email_outbox SET company_id = ?", (company_id,))

        # Sincronizar ticket_seq de cada empresa con sus tickets existentes.
        for crow in conn.execute("SELECT id, ticket_seq FROM companies").fetchall():
            cid = crow["id"]
            max_row = conn.execute(
                "SELECT MAX(CAST(SUBSTR(ref, 5) AS INTEGER)) AS max_n, COUNT(*) AS cnt "
                "FROM tickets WHERE company_id = ?",
                (cid,),
            ).fetchone()
            target = max(int(crow["ticket_seq"] or 0), int(max_row["max_n"] or 0), int(max_row["cnt"] or 0))
            if target != int(crow["ticket_seq"] or 0):
                conn.execute("UPDATE companies SET ticket_seq = ? WHERE id = ?", (target, cid))

        # ---- categories y sla_policies (UNIQUE compuesto por empresa) -----
        cat_sql = _table_sql(conn, "categories")
        if "UNIQUE (company_id, name)" not in cat_sql and "UNIQUE(company_id, name)" not in cat_sql:
            _rebuild_categories(conn, company_id)

        sla_sql = _table_sql(conn, "sla_policies")
        if (
            "UNIQUE (company_id, priority)" not in sla_sql
            and "UNIQUE(company_id, priority)" not in sla_sql
        ):
            _rebuild_sla_policies(conn, company_id)

        # ---- settings: clave primaria compuesta (company_id, key) ---------
        if "company_id" not in _columns(conn, "settings"):
            conn.execute("ALTER TABLE settings RENAME TO settings_legacy")
            conn.execute(
                "CREATE TABLE settings ("
                " company_id INTEGER NOT NULL DEFAULT 0,"
                " key TEXT NOT NULL,"
                " value TEXT NOT NULL,"
                " PRIMARY KEY (company_id, key))"
            )
            legacy = conn.execute("SELECT key, value FROM settings_legacy").fetchall()
            for row in legacy:
                conn.execute(
                    "INSERT OR IGNORE INTO settings (company_id, key, value) VALUES (0, ?, ?)",
                    (row["key"], row["value"]),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO settings (company_id, key, value) VALUES (?, ?, ?)",
                    (company_id, row["key"], row["value"]),
                )
            conn.execute("DROP TABLE settings_legacy")

        # Si ya hay usuarios (base migrada de producción), asegurar que la empresa
        # tenga categorías y políticas de SLA por defecto.
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            company_row = conn.execute(
                "SELECT name FROM companies WHERE id = ?", (company_id,)
            ).fetchone()
            tenants.seed_defaults(
                conn,
                company_id,
                company_row["name"] if company_row else config.DEFAULT_COMPANY_NAME,
            )

        # ---- índices por empresa -----------------------------------------
        conn.execute(
            "CREATE TABLE IF NOT EXISTS password_resets ("
            " token_hash TEXT PRIMARY KEY,"
            " user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,"
            " email TEXT NOT NULL,"
            " created_at TEXT NOT NULL,"
            " expires_at TEXT NOT NULL,"
            " used_at TEXT)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_resets_user ON password_resets(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_company ON users(company_id)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_company_status "
            "ON tickets(company_id, status)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_company_activity "
            "ON tickets(company_id, last_activity_at)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_categories_company ON categories(company_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sla_company ON sla_policies(company_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_outbox_company ON email_outbox(company_id)")

        # ---- clientes del técnico -----------------------------------------
        conn.execute(
            "CREATE TABLE IF NOT EXISTS clients ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " company_id INTEGER NOT NULL REFERENCES companies(id),"
            " name TEXT NOT NULL,"
            " contact_name TEXT,"
            " phone TEXT,"
            " email TEXT,"
            " address TEXT,"
            " notes TEXT,"
            " requester_id INTEGER REFERENCES users(id) ON DELETE SET NULL,"
            " created_at TEXT NOT NULL,"
            " updated_at TEXT NOT NULL)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_clients_company ON clients(company_id)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_clients_name "
            "ON clients(company_id, name COLLATE NOCASE)"
        )

        # ---- equipos del cliente (no activos internos de la empresa) ------
        conn.execute(
            "CREATE TABLE IF NOT EXISTS equipment ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " company_id INTEGER NOT NULL REFERENCES companies(id),"
            " client_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,"
            " name TEXT NOT NULL,"
            " kind TEXT,"
            " brand TEXT,"
            " model TEXT,"
            " serial_number TEXT,"
            " purchase_date TEXT,"
            " warranty_until TEXT,"
            " status TEXT NOT NULL DEFAULT 'active'"
            "   CHECK (status IN ('active', 'in_repair', 'retired', 'lost')),"
            " notes TEXT,"
            " created_at TEXT NOT NULL,"
            " updated_at TEXT NOT NULL)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_equipment_company ON equipment(company_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_equipment_status ON equipment(status)")

        # ---- lector de códigos: etiqueta de activo + vínculo con tickets --
        _add_column(conn, "companies", "equipment_seq", "INTEGER NOT NULL DEFAULT 0")
        _add_column(conn, "equipment", "asset_tag", "TEXT")
        _add_column(conn, "equipment", "barcode", "TEXT")
        _add_column(
            conn,
            "equipment",
            "client_id",
            "INTEGER REFERENCES clients(id) ON DELETE CASCADE",
        )
        _add_column(conn, "equipment", "kind", "TEXT")
        _add_column(conn, "equipment", "brand", "TEXT")
        _add_column(conn, "equipment", "model", "TEXT")
        _add_column(conn, "equipment", "prontofix_id", "TEXT")
        _add_column(
            conn,
            "tickets",
            "client_id",
            "INTEGER REFERENCES clients(id) ON DELETE SET NULL",
        )
        _add_column(
            conn,
            "tickets",
            "equipment_id",
            "INTEGER REFERENCES equipment(id) ON DELETE SET NULL",
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_equipment_client "
            "ON equipment(company_id, client_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_client ON tickets(company_id, client_id)"
        )

        # De la versión anterior (inventario interno): categoría -> tipo de equipo.
        equipment_cols = _columns(conn, "equipment")
        if "category" in equipment_cols:
            conn.execute(
                "UPDATE equipment SET kind = category "
                "WHERE (kind IS NULL OR TRIM(kind) = '') AND category IS NOT NULL"
            )
        if "assigned_to" in equipment_cols:
            # Los equipos asignados a un cliente del portal pasan a ser suyos.
            rows = conn.execute(
                "SELECT e.id, e.assigned_to, u.name, u.email, e.company_id "
                "FROM equipment e JOIN users u ON u.id = e.assigned_to "
                "WHERE e.client_id IS NULL AND u.role = 'requester'"
            ).fetchall()
            for row in rows:
                client_row = conn.execute(
                    "SELECT id FROM clients WHERE company_id = ? AND requester_id = ?",
                    (row["company_id"], row["assigned_to"]),
                ).fetchone()
                if client_row is None:
                    cur = conn.execute(
                        "INSERT INTO clients (company_id, name, email, requester_id, "
                        "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            row["company_id"],
                            row["name"],
                            row["email"],
                            row["assigned_to"],
                            now_iso(),
                            now_iso(),
                        ),
                    )
                    client_id = int(cur.lastrowid)
                else:
                    client_id = int(client_row["id"])
                conn.execute(
                    "UPDATE equipment SET client_id = ? WHERE id = ?",
                    (client_id, row["id"]),
                )
            conn.execute("DROP INDEX IF EXISTS idx_equipment_assigned")
            try:
                conn.execute("ALTER TABLE equipment DROP COLUMN assigned_to")
            except sqlite3.OperationalError:
                pass
        if "category" in equipment_cols:
            try:
                conn.execute("ALTER TABLE equipment DROP COLUMN category")
            except sqlite3.OperationalError:
                pass

        # Rellenar etiquetas EQ-00001 en equipos creados antes del lector.
        for crow in conn.execute("SELECT id FROM companies ORDER BY id").fetchall():
            cid = int(crow["id"])
            pending = conn.execute(
                "SELECT id FROM equipment WHERE company_id = ? "
                "AND (asset_tag IS NULL OR TRIM(asset_tag) = '') ORDER BY id",
                (cid,),
            ).fetchall()
            if not pending:
                continue
            max_tag = conn.execute(
                "SELECT MAX(CAST(SUBSTR(UPPER(asset_tag), 4) AS INTEGER)) AS n "
                "FROM equipment WHERE company_id = ? AND UPPER(asset_tag) LIKE 'EQ-%'",
                (cid,),
            ).fetchone()["n"]
            seq = int(
                conn.execute(
                    "SELECT equipment_seq FROM companies WHERE id = ?", (cid,)
                ).fetchone()[0]
                or 0
            )
            total = int(
                conn.execute(
                    "SELECT COUNT(*) FROM equipment WHERE company_id = ?", (cid,)
                ).fetchone()[0]
            )
            seq = max(seq, int(max_tag or 0), total)
            for row in pending:
                seq += 1
                conn.execute(
                    "UPDATE equipment SET asset_tag = ? WHERE id = ?",
                    (f"EQ-{seq:05d}", row["id"]),
                )
            conn.execute(
                "UPDATE companies SET equipment_seq = ? WHERE id = ?", (seq, cid)
            )

        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_equipment_tag "
            "ON equipment(company_id, asset_tag)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_equipment ON tickets(equipment_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_equipment_prontofix "
            "ON equipment(company_id, prontofix_id)"
        )

        # v9: un solo cliente por usuario del portal. Fusiona fichas duplicadas
        # (carrera check-then-insert) y después impone el índice único.
        dup_rows = conn.execute(
            "SELECT MIN(id) AS keep_id, company_id, requester_id FROM clients "
            "WHERE requester_id IS NOT NULL "
            "GROUP BY company_id, requester_id HAVING COUNT(*) > 1"
        ).fetchall()
        for keep_id, dup_company, dup_requester in dup_rows:
            others = [
                r[0]
                for r in conn.execute(
                    "SELECT id FROM clients WHERE company_id = ? AND requester_id = ? "
                    "AND id != ?",
                    (dup_company, dup_requester, keep_id),
                )
            ]
            for old_id in others:
                conn.execute(
                    "UPDATE tickets SET client_id = ? WHERE company_id = ? AND client_id = ?",
                    (keep_id, dup_company, old_id),
                )
                conn.execute(
                    "UPDATE equipment SET client_id = ? WHERE company_id = ? AND client_id = ?",
                    (keep_id, dup_company, old_id),
                )
                conn.execute("DELETE FROM clients WHERE id = ?", (old_id,))
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_clients_requester "
            "ON clients(company_id, requester_id)"
        )
        # Amplía el estado del outbox para poder marcar fallos de SMTP.
        outbox_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'email_outbox'"
        ).fetchone()
        if outbox_sql and "'failed'" not in (outbox_sql[0] or ""):
            conn.execute("ALTER TABLE email_outbox RENAME TO email_outbox_old")
            conn.execute(
                "CREATE TABLE email_outbox ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,"
                " to_email TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,"
                " status TEXT NOT NULL DEFAULT 'queued' "
                "   CHECK (status IN ('queued', 'sent', 'failed')),"
                " created_at TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO email_outbox (id, company_id, to_email, subject, body, status, created_at) "
                "SELECT id, company_id, to_email, subject, body, status, created_at FROM email_outbox_old"
            )
            conn.execute("DROP TABLE email_outbox_old")

        conn.execute("PRAGMA user_version = 9")
        conn.commit()
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def init_db(seed: bool = False) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    schema = config.SCHEMA_PATH.read_text(encoding="utf-8")
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(schema)
        _migrate(conn)
        with conn:
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT INTO settings (company_id, key, value) VALUES (0, ?, ?) "
                    "ON CONFLICT(company_id, key) DO NOTHING",
                    (key, value),
                )
        fk_issues = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_issues:
            logger.error("PRAGMA foreign_key_check encontró %d inconsistencia(s)", len(fk_issues))
        conn.commit()
    finally:
        conn.close()

    if seed:
        from app.seed import seed_demo

        seed_demo()
