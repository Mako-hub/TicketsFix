"""Server-to-server intake endpoint for external contact forms (makotech.ch)."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status

from app import config
from app.deps import Db
from app.models import ContactIntakeIn
from app.services import tickets as ticket_service

router = APIRouter(prefix="/api/intake", tags=["intake"])

MIN_KEY_LENGTH = 24


def require_intake_key(request: Request) -> None:
    expected = config.INTAKE_API_KEY
    if not expected or len(expected) < MIN_KEY_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Intake no configurado",
        )
    provided = request.headers.get("x-intake-key", "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clave de intake no válida",
        )


@router.post(
    "/contact",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_intake_key)],
)
def contact_intake(payload: ContactIntakeIn, bg: BackgroundTasks, db: Db) -> dict:
    result = ticket_service.create_intake_ticket(db, payload, bg=bg)
    return {
        "ok": True,
        "ticket_id": result["id"],
        "ticket_ref": result["ref"],
    }
