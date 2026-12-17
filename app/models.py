"""Request/response models for the TicketsFix API."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Role = Literal["admin", "agent", "requester"]
Status = Literal["open", "in_progress", "waiting", "resolved", "closed"]
Priority = Literal["low", "normal", "high", "urgent"]
Source = Literal["web", "email", "phone", "chat"]
IntakeType = Literal["service", "service-rca", "info-audit", "info-maint"]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _clean_email(value: str) -> str:
    value = value.strip().lower()
    if not EMAIL_RE.match(value):
        raise ValueError("Introduce un email válido")
    return value


def _clean_tags(tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in tags:
        tag = re.sub(r"\s+", "-", raw.strip().lower())[:30].strip("-")
        if not tag or tag in seen:
            continue
        seen.add(tag)
        cleaned.append(tag)
    if len(cleaned) > 10:
        raise ValueError("Máximo 10 etiquetas por ticket")
    return cleaned


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)

    _email = field_validator("email")(_clean_email)


class RegisterIn(BaseModel):
    company_name: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=200)

    _email = field_validator("email")(_clean_email)

    @field_validator("name", "company_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Este campo necesita al menos 2 caracteres")
        return value


class JoinCompanyIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=200)

    _email = field_validator("email")(_clean_email)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Este campo necesita al menos 2 caracteres")
        return value


class ResendIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    _email = field_validator("email")(_clean_email)


class ForgotPasswordIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    _email = field_validator("email")(_clean_email)


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=8, max_length=200)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class ProfileUpdateIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    title: str | None = Field(default=None, max_length=100)


class ContactIntakeIn(BaseModel):
    """Solicitud anónima recibida del formulario técnico de makotech.ch."""

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=160)
    platform: str = Field(default="Mixed", min_length=1, max_length=60)
    type: IntakeType = "service"
    details: str = Field(min_length=1, max_length=5000)
    lang: str = Field(default="es", max_length=8)

    _email = field_validator("email")(_clean_email)

    @field_validator("name", "platform")
    @classmethod
    def _single_line(cls, value: str) -> str:
        value = re.sub(r"[\r\n\t]+", " ", value)
        value = re.sub(r"\s{2,}", " ", value).strip()
        if not value:
            raise ValueError("Este campo no puede estar vacío")
        return value

    @field_validator("details")
    @classmethod
    def _strip_details(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Este campo no puede estar vacío")
        return value


class TicketCreateIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1, max_length=20000)
    priority: Priority = "normal"
    category_id: int | None = None
    client_id: int | None = None
    equipment_id: int | None = None
    assignee_id: int | None = None
    tags: list[str] = Field(default_factory=list)
    source: Source = "web"

    _tags = field_validator("tags")(_clean_tags)

    @field_validator("subject", "description")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Este campo no puede estar vacío")
        return value


class TicketUpdateIn(BaseModel):
    subject: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=20000)
    status: Status | None = None
    priority: Priority | None = None
    category_id: int | None = None
    client_id: int | None = None
    equipment_id: int | None = None
    assignee_id: int | None = None
    tags: list[str] | None = None
    source: Source | None = None

    @field_validator("subject", "description")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Este campo no puede estar vacío")
        return value

    @field_validator("tags")
    @classmethod
    def _tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_tags(value)


class CommentCreateIn(BaseModel):
    body: str = Field(min_length=1, max_length=10000)
    is_internal: bool = False

    @field_validator("body")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El comentario no puede estar vacío")
        return value


class UserCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str | None = Field(default=None, min_length=8, max_length=200)
    role: Role = "requester"
    title: str | None = Field(default=None, max_length=100)
    avatar_color: str | None = None

    _email = field_validator("email")(_clean_email)

    @field_validator("avatar_color")
    @classmethod
    def _color(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not HEX_COLOR_RE.match(value):
            raise ValueError("El color debe tener formato #RRGGBB")
        return value.lower()


class UserUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    email: str | None = Field(default=None, min_length=3, max_length=254)
    password: str | None = Field(default=None, min_length=8, max_length=200)
    role: Role | None = None
    title: str | None = Field(default=None, max_length=100)
    avatar_color: str | None = None
    is_active: bool | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        return None if value is None else _clean_email(value)

    @field_validator("avatar_color")
    @classmethod
    def _color(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not HEX_COLOR_RE.match(value):
            raise ValueError("El color debe tener formato #RRGGBB")
        return value.lower()


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    color: str = Field(default="#64748b")
    sort_order: int = Field(default=0, ge=0, le=999)
    is_active: bool = True

    @field_validator("color")
    @classmethod
    def _color(cls, value: str) -> str:
        if not HEX_COLOR_RE.match(value):
            raise ValueError("El color debe tener formato #RRGGBB")
        return value.lower()


class SlaPolicyIn(BaseModel):
    first_response_minutes: int = Field(ge=5, le=100_000)
    resolution_minutes: int = Field(ge=5, le=100_000)
    is_active: bool = True

    @field_validator("resolution_minutes")
    @classmethod
    def _resolution_after_response(cls, value: int, info) -> int:
        first = info.data.get("first_response_minutes")
        if first is not None and value < first:
            raise ValueError("La resolución no puede ser más rápida que la primera respuesta")
        return value


class SettingsIn(BaseModel):
    site_name: str = Field(min_length=1, max_length=60)
    support_email: str = Field(min_length=3, max_length=254)
    auto_assign: bool = False
    email_notifications: bool | None = None
    allow_client_signup: bool | None = None

    _email = field_validator("support_email")(_clean_email)


class NotificationsReadIn(BaseModel):
    all: bool = False
    ids: list[int] = Field(default_factory=list)


class TicketBulkIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)
    action: Literal["assign_me", "unassign", "status", "priority"]
    value: str | None = None


# ---- Plataforma (superadmin) ------------------------------------------------


class CompanyCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    admin_name: str = Field(min_length=2, max_length=80)
    admin_email: str = Field(min_length=3, max_length=254)
    admin_password: str | None = Field(default=None, min_length=8, max_length=200)

    _admin_email = field_validator("admin_email")(_clean_email)

    @field_validator("name", "admin_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Este campo necesita al menos 2 caracteres")
        return value


class CompanyUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("El nombre necesita al menos 2 caracteres")
        return value


# ---- Clientes (persona o empresa atendida por el técnico) ------------------

class ClientIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    contact_name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("name", "contact_name", "phone", "address", "notes")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if not value:
            return None
        return value

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not value:
            return None
        if "@" not in value or "." not in value.split("@", 1)[1]:
            raise ValueError("Email no válido")
        return value


class ClientUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    contact_name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("name", "contact_name", "phone", "address", "notes")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        return value or None

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not value:
            return None
        if "@" not in value or "." not in value.split("@", 1)[1]:
            raise ValueError("Email no válido")
        return value


# ---- Equipos del cliente ----------------------------------------------------

EquipmentStatus = Literal["active", "in_repair", "retired", "lost"]
EquipmentKind = Literal[
    "laptop", "desktop", "printer", "scanner", "monitor", "server",
    "network", "phone", "other",
]


def _clean_prontofix_id(value: str | None) -> str | None:
    if value is None:
        return None
    digits = "".join(ch for ch in value if ch.isdigit())
    if not digits:
        return None
    if len(digits) != 9:
        raise ValueError("El ID de ProntoFix debe tener 9 dígitos (ej. 123 456 789)")
    return f"{digits[:3]} {digits[3:6]} {digits[6:]}"


class EquipmentIn(BaseModel):
    client_id: int | None = None
    name: str | None = Field(default=None, max_length=100)
    kind: EquipmentKind | None = None
    brand: str | None = Field(default=None, max_length=60)
    model: str | None = Field(default=None, max_length=60)
    asset_tag: str | None = Field(default=None, max_length=40)
    barcode: str | None = Field(default=None, max_length=40)
    serial_number: str | None = Field(default=None, max_length=100)
    prontofix_id: str | None = Field(default=None, max_length=20)
    purchase_date: str | None = None
    warranty_until: str | None = None
    status: EquipmentStatus = "active"
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "brand", "model", "notes")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        return value or None

    @field_validator("asset_tag", "barcode", "serial_number")
    @classmethod
    def _strip_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("prontofix_id")
    @classmethod
    def _prontofix(cls, value: str | None) -> str | None:
        return _clean_prontofix_id(value)

    @model_validator(mode="after")
    def _has_label(self):
        if not (self.name or self.brand or self.model or self.kind):
            raise ValueError("Indica al menos el tipo o la marca del equipo")
        return self


class EquipmentUpdateIn(BaseModel):
    client_id: int | None = None
    name: str | None = Field(default=None, max_length=100)
    kind: EquipmentKind | None = None
    brand: str | None = Field(default=None, max_length=60)
    model: str | None = Field(default=None, max_length=60)
    asset_tag: str | None = Field(default=None, max_length=40)
    barcode: str | None = Field(default=None, max_length=40)
    serial_number: str | None = Field(default=None, max_length=100)
    prontofix_id: str | None = Field(default=None, max_length=20)
    purchase_date: str | None = None
    warranty_until: str | None = None
    status: EquipmentStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "brand", "model", "notes", "asset_tag", "barcode", "serial_number")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("prontofix_id")
    @classmethod
    def _prontofix(cls, value: str | None) -> str | None:
        return _clean_prontofix_id(value)

