"""Equipos de los clientes (hardware que el técnico repara o mantiene).

Cada equipo pertenece a un cliente de la empresa; el técnico los crea desde el
ticket o desde el listado. Incluye lector de códigos: búsqueda interna por
etiqueta, número de serie o código de barras, y sugerencia externa desde las
bases abiertas de Open Food/Products/Beauty Facts cuando el código no está en
el inventario.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from fastapi import APIRouter, HTTPException

from app import config, security
from app.deps import CurrentUser, Db, StaffUser
from app.models import EquipmentIn, EquipmentUpdateIn
from app.services import clients as clients_service
from app.services import tenants

router = APIRouter(prefix="/api", tags=["equipment"])

EQUIP_STATUS_LABELS = {
    "active": "Activo",
    "in_repair": "En reparación",
    "retired": "Retirado",
    "lost": "Perdido",
}

KIND_LABELS = {
    "laptop": "Portátil",
    "desktop": "Sobremesa",
    "printer": "Impresora",
    "scanner": "Escáner",
    "monitor": "Monitor",
    "server": "Servidor",
    "network": "Red",
    "phone": "Móvil",
    "other": "Otro",
}

STATUS_ORDER = {"active": 0, "in_repair": 1, "lost": 2, "retired": 3}

# --- bases abiertas (sin clave) -------------------------------------------
FACTS_SOURCES = (
    "https://world.openproductsfacts.org/api/v2/product/{code}.json",
    "https://world.openfoodfacts.org/api/v2/product/{code}.json",
    "https://world.openbeautyfacts.org/api/v2/product/{code}.json",
)
FACTS_FIELDS = "product_name,product_name_es,generic_name,brands,categories,image_small_url"
FACTS_UA = f"TicketsFix/1.0 ({config.PUBLIC_URL})"

_lookup_cache: dict[str, tuple[float, dict | None]] = {}
_lookup_lock = threading.Lock()
LOOKUP_TTL = 3600
LOOKUP_MAX_ENTRIES = 500


def _serialize_equipment(row: sqlite3.Row) -> dict:
    keys = row.keys()
    return {
        "id": row["id"],
        "company_id": row["company_id"],
        "client_id": row["client_id"] if "client_id" in keys else None,
        "client_name": row["client_name"] if "client_name" in keys else None,
        "client_contact": row["client_contact"] if "client_contact" in keys else None,
        "client_phone": row["client_phone"] if "client_phone" in keys else None,
        "client_email": row["client_email"] if "client_email" in keys else None,
        "asset_tag": row["asset_tag"] if "asset_tag" in keys else None,
        "barcode": row["barcode"] if "barcode" in keys else None,
        "name": row["name"],
        "kind": row["kind"] if "kind" in keys else None,
        "kind_label": KIND_LABELS.get(row["kind"], row["kind"]) if "kind" in keys else None,
        "brand": row["brand"] if "brand" in keys else None,
        "model": row["model"] if "model" in keys else None,
        "serial_number": row["serial_number"],
        "prontofix_id": row["prontofix_id"] if "prontofix_id" in keys else None,
        "purchase_date": row["purchase_date"],
        "warranty_until": row["warranty_until"],
        "status": row["status"],
        "status_label": EQUIP_STATUS_LABELS.get(row["status"], row["status"]),
        "notes": row["notes"],
        "tickets_count": row["tickets_count"] if "tickets_count" in keys else 0,
        "last_ticket_at": row["last_ticket_at"] if "last_ticket_at" in keys else None,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


EQUIPMENT_SELECT = """
SELECT e.id, e.company_id, e.client_id, e.asset_tag, e.barcode, e.name, e.kind,
       e.brand, e.model, e.serial_number, e.prontofix_id, e.purchase_date, e.warranty_until,
       e.status, e.notes, e.created_at, e.updated_at,
       c.name AS client_name, c.contact_name AS client_contact,
       c.phone AS client_phone, c.email AS client_email,
       (SELECT COUNT(*) FROM tickets t WHERE t.equipment_id = e.id
         AND t.status IN ('open', 'in_progress', 'waiting')) AS tickets_count,
       (SELECT MAX(t.last_activity_at) FROM tickets t WHERE t.equipment_id = e.id)
         AS last_ticket_at
FROM equipment e
LEFT JOIN clients c ON c.id = e.client_id
"""


def _clean_code(raw: str) -> str:
    """Extrae el código de un texto escaneado (etiqueta, serial o URL del QR)."""
    code = (raw or "").strip()
    if not code:
        return ""
    if "://" in code or "#" in code or "?" in code:
        target = code.split("#", 1)[1] if "#" in code else code
        parsed = urllib.parse.urlparse(target if target.startswith("/") else "/" + target)
        query = urllib.parse.parse_qs(parsed.query)
        for key in ("scan", "code", "tag"):
            if query.get(key):
                code = query[key][0]
                break
        else:
            tail = parsed.path.rstrip("/").rsplit("/", 1)[-1]
            if tail:
                code = tail
    return code.strip()[:120]


def _normalize_tag(raw: str | None) -> str | None:
    if raw is None:
        return None
    tag = raw.strip().upper().replace(" ", "-")[:40]
    return tag or None


def _tag_taken(
    db: sqlite3.Connection, company_id: int, tag: str | None, skip_id: int | None = None
) -> bool:
    if not tag:
        return False
    row = db.execute(
        "SELECT id FROM equipment WHERE company_id = ? AND UPPER(asset_tag) = ?",
        (company_id, tag),
    ).fetchone()
    return bool(row and int(row["id"]) != (skip_id or 0))


def _find_equipment(
    db: sqlite3.Connection, company_id: int, code: str, client_id: int | None = None
) -> sqlite3.Row | None:
    extra, extra_params = _scope_clause({"role": "requester"}, client_id)
    return db.execute(
        EQUIPMENT_SELECT
        + " WHERE e.company_id = ? AND (UPPER(e.asset_tag) = UPPER(?)"
        " OR LOWER(e.serial_number) = LOWER(?) OR e.barcode = ?)"
        + extra
        + " ORDER BY e.id LIMIT 1",
        (company_id, code, code, code, *extra_params),
    ).fetchone()


def _validate_client(db: sqlite3.Connection, company_id: int, client_id: int) -> sqlite3.Row:
    return clients_service.load_client(db, company_id, client_id)

def _requester_client_id(db: sqlite3.Connection, user: dict) -> int | None:
    """Devuelve el cliente propio del usuario del portal (sin crearlo en GET)."""
    if user["role"] in ("admin", "agent"):
        return None
    row = db.execute(
        "SELECT id FROM clients WHERE company_id = ? AND requester_id = ?",
        (user["company_id"], user["id"]),
    ).fetchone()
    return int(row["id"]) if row else -1


def _scope_clause(user: dict, client_scope: int | None, alias: str = "e") -> tuple[str, list]:
    if client_scope is None:
        return "", []
    return f" AND {alias}.client_id = ?", [client_scope]



def _display_name(
    kind: str | None, brand: str | None, model: str | None, name: str | None
) -> str:
    if name:
        return name[:100]
    label = " ".join(part for part in (brand, model) if part)
    if label:
        return label[:100]
    if kind:
        return KIND_LABELS.get(kind, kind)[:100]
    return "Equipo"


def _suggestion_from_payload(code: str, payload: dict) -> dict | None:
    product = payload.get("product") or {}
    name = (
        product.get("product_name_es")
        or product.get("product_name")
        or product.get("generic_name")
        or ""
    ).strip()
    if not name:
        return None
    brand = (product.get("brands") or "").split(",")[0].strip()
    categories = (product.get("categories") or "").split(",")
    # Solo anteponemos la marca cuando aporta y no está ya en el nombre.
    short_brand = re.split(r"[\s/]+", brand)[0] if brand else ""
    label = name
    if short_brand and len(short_brand) <= 20 and short_brand.lower() not in name.lower():
        label = f"{short_brand} {name}"
    return {
        "code": code,
        "name": label[:100],
        "brand": brand[:60],
        "category": (categories[0].strip() if categories and categories[0].strip() else "")[:60],
        "image_url": product.get("image_small_url") or None,
        "source": "openfacts",
    }


def _fetch_facts(template: str, code: str) -> dict | None:
    url = template.format(code=code) + "?" + urllib.parse.urlencode({"fields": FACTS_FIELDS})
    request = urllib.request.Request(url, headers={"User-Agent": FACTS_UA})
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    if not isinstance(payload, dict):
        return None
    return _suggestion_from_payload(code, payload)


def _facts_lookup(code: str) -> dict | None:
    """Consulta las bases abiertas Facts en paralelo. Devuelve sugerencia o None."""
    if not re.fullmatch(r"\d{8,14}", code):
        return None
    now = time.time()
    with _lookup_lock:
        cached = _lookup_cache.get(code)
        if cached and now - cached[0] < LOOKUP_TTL:
            return cached[1]

    suggestion: dict | None = None
    pool = ThreadPoolExecutor(max_workers=len(FACTS_SOURCES))
    try:
        pending = {
            pool.submit(_fetch_facts, template, code): index
            for index, template in enumerate(FACTS_SOURCES)
        }
        for future in as_completed(pending):
            result = future.result()
            if result:
                suggestion = result
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    with _lookup_lock:
        if len(_lookup_cache) >= LOOKUP_MAX_ENTRIES:
            # Poda entradas caducadas y, si aún supera el tope, elimina las más antiguas.
            expired = [k for k, (ts, _) in _lookup_cache.items() if now - ts >= LOOKUP_TTL]
            for k in expired:
                _lookup_cache.pop(k, None)
            if len(_lookup_cache) >= LOOKUP_MAX_ENTRIES:
                oldest = sorted(_lookup_cache.items(), key=lambda kv: kv[1][0])[:100]
                for k, _ in oldest:
                    _lookup_cache.pop(k, None)
        _lookup_cache[code] = (now, suggestion)
    return suggestion


@router.get("/equipment")
def list_equipment(
    user: CurrentUser,
    db: Db,
    status: str | None = None,
    q: str | None = None,
    client_id: int | None = None,
    limit: int = 500,
) -> dict:
    company_id = user["company_id"]
    capped = min(2000, max(1, limit))
    where = ["e.company_id = ?"]
    params: list[object] = [company_id]
    client_scope = _requester_client_id(db, user)
    if client_scope is not None:
        where.append("e.client_id = ?")
        params.append(client_scope)
    elif client_id is not None:
        where.append("e.client_id = ?")
        params.append(client_id)
    if status and status in ("active", "in_repair", "retired", "lost"):
        where.append("e.status = ?")
        params.append(status)
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        where.append(
            "(e.name LIKE ? ESCAPE '\\' OR e.serial_number LIKE ? ESCAPE '\\' "
            "OR e.brand LIKE ? ESCAPE '\\' OR e.model LIKE ? ESCAPE '\\' "
            "OR e.asset_tag LIKE ? ESCAPE '\\' OR e.barcode LIKE ? ESCAPE '\\' "
            "OR c.name LIKE ? ESCAPE '\\' OR c.contact_name LIKE ? ESCAPE '\\')"
        )
        params.extend([like] * 8)
    clause = " WHERE " + " AND ".join(where)
    rows = db.execute(
        EQUIPMENT_SELECT + clause + " ORDER BY e.name COLLATE NOCASE LIMIT ?",
        [*params, capped],
    ).fetchall()
    return {"items": [_serialize_equipment(row) for row in rows]}


@router.get("/equipment/lookup")
def lookup_equipment(user: CurrentUser, db: Db, code: str) -> dict:
    """Busca un código escaneado: primero los equipos del cliente, luego Facts."""
    cleaned = _clean_code(code)
    if not cleaned:
        raise HTTPException(status_code=400, detail="Código vacío")
    row = _find_equipment(
        db, user["company_id"], cleaned, client_id=_requester_client_id(db, user)
    )
    if row is not None:
        return {
            "code": cleaned,
            "match": "inventory",
            "equipment": _serialize_equipment(row),
            "suggestion": None,
        }
    return {
        "code": cleaned,
        "match": "none",
        "equipment": None,
        "suggestion": _facts_lookup(cleaned),
    }


@router.get("/equipment/{equipment_id}")
def get_equipment(equipment_id: int, user: CurrentUser, db: Db) -> dict:
    extra, extra_params = _scope_clause(
        user, _requester_client_id(db, user)
    )
    row = db.execute(
        EQUIPMENT_SELECT + " WHERE e.id = ? AND e.company_id = ?" + extra,
        (equipment_id, user["company_id"], *extra_params),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return {"equipment": _serialize_equipment(row)}


@router.post("/equipment", status_code=201)
def create_equipment(payload: EquipmentIn, user: StaffUser, db: Db) -> dict:
    company_id = user["company_id"]
    client_scope = _requester_client_id(db, user)
    if client_scope is not None:
        if client_scope < 0:
            own = clients_service.find_or_create_for_user(db, user)
            client_scope = int(own["id"])
        if payload.client_id is not None and int(payload.client_id) != client_scope:
            raise HTTPException(status_code=403, detail="No puedes usar otro cliente")
        client_id = client_scope
    else:
        if payload.client_id is None:
            raise HTTPException(status_code=400, detail="Selecciona un cliente")
        client_id = int(payload.client_id)
        _validate_client(db, company_id, client_id)
    now = security.now_iso()

    tag = _normalize_tag(payload.asset_tag)
    if _tag_taken(db, company_id, tag):
        raise HTTPException(status_code=400, detail="err_equip_tag_dup")

    with db:
        if not tag:
            tag = tenants.next_equipment_tag(db, company_id)
        cur = db.execute(
            "INSERT INTO equipment (company_id, client_id, asset_tag, barcode, name, kind,"
            " brand, model, serial_number, prontofix_id, purchase_date, warranty_until, status, notes,"
            " created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                company_id,
                client_id,
                tag,
                payload.barcode,
                _display_name(payload.kind, payload.brand, payload.model, payload.name),
                payload.kind,
                payload.brand,
                payload.model,
                payload.serial_number,
                payload.prontofix_id,
                payload.purchase_date,
                payload.warranty_until,
                payload.status,
                payload.notes,
                now,
                now,
            ),
        )
    row = db.execute(EQUIPMENT_SELECT + " WHERE e.id = ?", (int(cur.lastrowid),)).fetchone()
    return {"equipment": _serialize_equipment(row)}


@router.patch("/equipment/{equipment_id}")
def update_equipment(
    equipment_id: int, payload: EquipmentUpdateIn, user: StaffUser, db: Db
) -> dict:
    company_id = user["company_id"]
    client_scope = _requester_client_id(db, user)
    extra, extra_params = _scope_clause(user, client_scope, alias="equipment")
    current = db.execute(
        "SELECT * FROM equipment WHERE id = ? AND company_id = ?" + extra,
        (equipment_id, company_id, *extra_params),
    ).fetchone()
    if current is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")

    if payload.client_id is not None:
        if client_scope is not None and int(payload.client_id) != client_scope:
            raise HTTPException(status_code=403, detail="No puedes mover el equipo a otro cliente")
        _validate_client(db, company_id, payload.client_id)

    provided = payload.model_fields_set
    mapping = {
        "name": lambda v: v,
        "kind": lambda v: v,
        "brand": lambda v: v,
        "model": lambda v: v,
        "barcode": lambda v: v,
        "serial_number": lambda v: v,
        "prontofix_id": lambda v: v,
        "purchase_date": lambda v: v,
        "warranty_until": lambda v: v,
        "status": lambda v: v,
        "notes": lambda v: v,
        "client_id": lambda v: v,
    }
    updates: list[str] = []
    params: list[object] = []
    for field, transform in mapping.items():
        if field in provided:
            updates.append(f"{field} = ?")
            params.append(transform(getattr(payload, field)))

    if "asset_tag" in provided:
        tag = _normalize_tag(payload.asset_tag)
        if tag and _tag_taken(db, company_id, tag, skip_id=equipment_id):
            raise HTTPException(status_code=400, detail="err_equip_tag_dup")
        updates.append("asset_tag = ?")
        params.append(tag)

    if {
        "name",
        "kind",
        "brand",
        "model",
    } & provided:
        name = payload.name if "name" in provided else current["name"]
        kind = payload.kind if "kind" in provided else current["kind"]
        brand = payload.brand if "brand" in provided else current["brand"]
        model = payload.model if "model" in provided else current["model"]
        updates.append("name = ?")
        params.append(_display_name(kind, brand, model, name))

    if not updates:
        raise HTTPException(status_code=400, detail="No hay campos para actualizar")

    updates.append("updated_at = ?")
    params.append(security.now_iso())
    params.extend([equipment_id, company_id])

    with db:
        db.execute(
            f"UPDATE equipment SET {', '.join(updates)} WHERE id = ? AND company_id = ?",
            params,
        )

    fresh = db.execute(
        EQUIPMENT_SELECT + " WHERE e.id = ? AND e.company_id = ?",
        (equipment_id, company_id),
    ).fetchone()
    return {"equipment": _serialize_equipment(fresh)}


@router.delete("/equipment/{equipment_id}")
def delete_equipment(equipment_id: int, user: StaffUser, db: Db) -> dict:
    company_id = user["company_id"]
    extra, extra_params = _scope_clause(user, _requester_client_id(db, user), alias="equipment")
    row = db.execute(
        "SELECT id FROM equipment WHERE id = ? AND company_id = ?" + extra,
        (equipment_id, company_id, *extra_params),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    with db:
        db.execute(
            "DELETE FROM equipment WHERE id = ? AND company_id = ?",
            (equipment_id, company_id),
        )
    return {"ok": True}
