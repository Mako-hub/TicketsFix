"""Deterministic demo data so the product is alive on first run."""

from __future__ import annotations

import json
import random
from datetime import timedelta

from app import config
from app.db import connect
from app.security import hash_password, iso, utcnow
from app.services import tenants

RNG = random.Random(42)

USERS = [
    ("admin@ticketsfix.app", "Ana Ruiz", "Admin123!", "admin", "Responsable de soporte", "#6366f1"),
    ("sofia@ticketsfix.app", "Sofía Marín", "Agent123!", "agent", "Soporte N2", "#ec4899"),
    ("diego@ticketsfix.app", "Diego Torres", "Agent123!", "agent", "Soporte N1", "#0ea5e9"),
    ("cliente@ticketsfix.app", "Carla Méndez", "Client123!", "requester", "Product Manager · Acme", "#f97316"),
    ("luis@nimbus.io", "Luis Ortega", "Demo123!", "requester", "CTO · Nimbus", "#10b981"),
    ("elena@vertex.dev", "Elena Vidal", "Demo123!", "requester", "Ops Lead · Vertex", "#8b5cf6"),
    ("marcos@lumen.co", "Marcos Rey", "Demo123!", "requester", "Founder · Lumen", "#eab308"),
]

CATEGORIES = [
    ("Técnico", "Incidencias y errores del producto", "#6366f1", 1),
    ("Facturación", "Cobros, facturas y reembolsos", "#10b981", 2),
    ("Cuenta y acceso", "Usuarios, permisos y seguridad", "#f97316", 3),
    ("Solicitud de función", "Ideas y mejoras para el producto", "#8b5cf6", 4),
    ("Consulta general", "Dudas comerciales y de uso", "#0ea5e9", 5),
]


# Clientes del taller: personas o empresas con equipos informáticos.
# requester_email enlaza la ficha con una cuenta del portal cuando existe.
CLIENTS = [
    {
        "name": "Clínica Dental Sonrisa",
        "contact_name": "Dra. Marta Vidal",
        "phone": "+34 611 223 344",
        "email": "carla@clinicasonrisa.es",
        "address": "Av. Diagonal 220, Barcelona",
        "requester_email": "cliente@ticketsfix.app",
        "notes": "Dos consultas y recepción. Prioridad alta en horario de citas.",
    },
    {
        "name": "Nimbus Studio",
        "contact_name": "Luis Ortega",
        "phone": "+34 622 334 455",
        "email": "luis@nimbus.io",
        "address": "Carrer de Pallars 108, Barcelona",
        "requester_email": "luis@nimbus.io",
        "notes": "Estudio de diseño. Trabajan con archivos grandes.",
    },
    {
        "name": "Vertex Legal",
        "contact_name": "Elena Vidal",
        "phone": "+34 633 445 566",
        "email": "elena@vertex.dev",
        "address": "Calle Serrano 41, Madrid",
        "requester_email": "elena@vertex.dev",
        "notes": "Despacho jurídico. Equipos con cifrado de disco.",
    },
    {
        "name": "Lumen Café",
        "contact_name": "Marcos Rey",
        "phone": "+34 644 556 677",
        "email": "marcos@lumen.co",
        "address": "Rúa do Franco 12, Santiago",
        "requester_email": "marcos@lumen.co",
        "notes": "Local con TPV y red wifi para clientes.",
    },
]

EQUIPMENT = [
    ("Clínica Dental Sonrisa", "Recepción · HP ProDesk", "desktop", "HP", "ProDesk 400 G9", "SN-HP400-1182"),
    ("Clínica Dental Sonrisa", "Impresora etiquetas", "printer", "Zebra", "ZD220", "SN-ZD220-4410"),
    ("Clínica Dental Sonrisa", "Escáner intraoral", "scanner", "Medit", "i700", "SN-MEDIT-7781"),
    ("Nimbus Studio", "MacBook Pro de Luis", "laptop", "Apple", "MacBook Pro 14 M3", "SN-APPLE-9931"),
    ("Nimbus Studio", "Monitor Dell 27", "monitor", "Dell", "U2723QE", "SN-DELL-2255"),
    ("Vertex Legal", "Portátil Elena", "laptop", "Lenovo", "ThinkPad T14", "SN-LEN-6612"),
    ("Vertex Legal", "Servidor de expedientes", "server", "Dell", "PowerEdge T150", "SN-DELL-8890"),
    ("Lumen Café", "TPV mostrador", "desktop", "Epson", "TM-T20III", "SN-EPSON-3345"),
    ("Lumen Café", "Router wifi", "network", "Ubiquiti", "UniFi U6-LR", "SN-UBI-5521"),
]

POLICIES = {
    "urgent": ("Urgente", 30, 240),
    "high": ("Alta", 120, 1440),
    "normal": ("Normal", 480, 2880),
    "low": ("Baja", 1440, 7200),
}

TICKETS = [
    {
        "subject": "No puedo iniciar sesión con SSO", "equipment": "Recepción · HP ProDesk",
        "description": "Desde esta mañana el botón de SSO devuelve un error genérico. He probado en Chrome y Firefox y ocurre lo mismo. El acceso con contraseña sí funciona.",
        "priority": "high", "category": "Técnico", "requester": 3, "assignee": 1,
        "status": "in_progress", "age": 0.4, "tags": ["acceso", "sso"],
        "thread": [
            (0, "Adjunto captura del error, aparece justo después de elegir el proveedor.", False),
            (1, "Gracias Carla. Estamos revisando la configuración del proveedor; parece que el certificado se renovó anoche. Te confirmo en cuanto tenga novedades.", False),
            (1, "Nota interna: el certificado del IdP caducó y hay que pedir uno nuevo a IT.", True),
        ],
    },
    {
        "subject": "Factura duplicada del mes de noviembre",
        "description": "Se nos ha cobrado dos veces la suscripción de noviembre. Necesitamos el reembolso del duplicado y la factura corregida.",
        "priority": "urgent", "category": "Facturación", "requester": 4, "assignee": 2,
        "status": "resolved", "age": 6.2, "tags": ["facturación", "reembolso"],
        "thread": [
            (0, "El cargo duplicado es de 249 € y aparece el 4 de noviembre.", False),
            (1, "Confirmado, fue un error de nuestro sistema de reintentos. He emitido el reembolso y la factura rectificada.", False),
            (0, "Recibido, gracias por la rapidez.", False),
        ],
    },
    {
        "subject": "La exportación a CSV corta los acentos",
        "description": "Al exportar la lista de contactos, los nombres con tildes o ñ aparecen con caracteres extraños. El archivo se abre con Excel.",
        "priority": "normal", "category": "Técnico", "requester": 5, "assignee": None,
        "status": "open", "age": 0.2, "tags": ["bug", "exportación"],
        "thread": [],
    },
    {
        "subject": "Solicitud: modo oscuro en el panel",
        "description": "Trabajamos muchas horas en el panel y un tema oscuro nativo ayudaría mucho. ¿Está en la hoja de ruta?",
        "priority": "low", "category": "Solicitud de función", "requester": 6, "assignee": 1,
        "status": "waiting", "age": 4.5, "tags": ["ux", "feature"],
        "thread": [
            (0, "No es urgente, pero sería muy bienvenido por el equipo.", False),
            (1, "Está en la hoja de ruta para el próximo trimestre. Te avisaremos en cuanto esté en beta.", False),
        ],
    },
    {
        "subject": "Error 500 al subir un archivo de 8 MB", "equipment": "MacBook Pro de Luis",
        "description": "Al adjuntar un PDF de 8 MB en un ticket, la subida falla con error 500. Con archivos pequeños funciona.",
        "priority": "high", "category": "Técnico", "requester": 3, "assignee": 2,
        "status": "in_progress", "age": 0.55, "tags": ["bug", "adjuntos"],
        "thread": [
            (0, "El archivo es un contrato escaneado, no contiene nada raro.", False),
            (1, "Reproducido. El límite del proxy está por debajo del de la aplicación; lo estamos alineando.", False),
        ],
    },
    {
        "subject": "¿Cómo cambio el email de mi cuenta?",
        "description": "Quiero pasar de mi correo personal al corporativo. No encuentro la opción en ajustes.",
        "priority": "normal", "category": "Cuenta y acceso", "requester": 4, "assignee": 1,
        "status": "resolved", "age": 9.0, "tags": ["cuenta"],
        "thread": [
            (0, "Mi correo actual es luis@nimbus.io y quiero pasar a luis@nimbus.com.", False),
            (1, "Puedes hacerlo desde Ajustes → Perfil → Email. Te he enviado una guía paso a paso por correo.", False),
        ],
    },
    {
        "subject": "Cobro recurrente rechazado sin motivo",
        "description": "La tarjeta es válida y el banco no muestra ningún intento. El panel dice que el pago está pendiente desde hace tres días.",
        "priority": "urgent", "category": "Facturación", "requester": 5, "assignee": None,
        "status": "open", "age": 0.1, "tags": ["pagos", "urgente"],
        "thread": [],
    },
    {
        "subject": "Añadir campos personalizados al formulario",
        "description": "Necesitamos un campo de tipo selector para etiquetar el centro de coste en cada ticket.",
        "priority": "normal", "category": "Solicitud de función", "requester": 6, "assignee": None,
        "status": "open", "age": 2.3, "tags": ["feature", "formularios"],
        "thread": [],
    },
    {
        "subject": "El tablero no actualiza en tiempo real", "equipment": "Monitor Dell 27",
        "description": "Los contadores del dashboard se quedan congelados hasta que recargo manualmente la página. Ocurre desde la última actualización.",
        "priority": "normal", "category": "Técnico", "requester": 3, "assignee": 1,
        "status": "waiting", "age": 1.5, "tags": ["dashboard", "bug"],
        "thread": [
            (0, "Ayer funcionaba. Hoy los números no cambian aunque cree tickets nuevos.", False),
            (1, "Hemos desplegado una corrección. ¿Puedes confirmar si sigue ocurriendo tras recargar?", False),
            (0, "Sigue igual, probado en dos equipos.", False),
        ],
    },
    {
        "subject": "Solicito factura a nombre de mi empresa",
        "description": "Necesito que las facturas incluyan el CIF y la dirección fiscal de Nimbus S.L.",
        "priority": "low", "category": "Facturación", "requester": 4, "assignee": 2,
        "status": "closed", "age": 18.0, "tags": ["facturación"],
        "thread": [
            (0, "Adjunto los datos fiscales actualizados.", False),
            (1, "Aplicado a tu cuenta. Las próximas facturas saldrán con los datos nuevos.", False),
        ],
    },
    {
        "subject": "Acceso bloqueado tras cambiar de móvil",
        "description": "He cambiado de teléfono y el autenticador ya no genera códigos válidos. No tengo códigos de recuperación.",
        "priority": "high", "category": "Cuenta y acceso", "requester": 5, "assignee": 1,
        "status": "resolved", "age": 12.0, "tags": ["2fa", "acceso"],
        "thread": [
            (0, "Necesito recuperar el acceso hoy, tengo una demo mañana.", False),
            (1, "Identidad verificada por videollamada. He restablecido el segundo factor; revisa tu correo.", False),
            (0, "Ya entro. Gracias.", False),
        ],
    },
    {
        "subject": "Integración con Slack: los webhooks fallan",
        "description": "Los avisos de ticket nuevo no llegan al canal de soporte. El webhook responde 403 desde ayer.",
        "priority": "high", "category": "Técnico", "requester": 6, "assignee": 2,
        "status": "in_progress", "age": 0.45, "tags": ["integraciones", "slack"],
        "thread": [
            (0, "El webhook es nuevo, generado ayer por la tarde.", False),
            (1, "Slack ha cambiado el formato de los permisos. Estamos actualizando la integración.", False),
        ],
    },
    {
        "subject": "Duda sobre el plan Enterprise",
        "description": "Estamos evaluando el plan Enterprise para 40 usuarios. ¿Incluye SSO y auditoría avanzada?",
        "priority": "low", "category": "Consulta general", "requester": 3, "assignee": None,
        "status": "open", "age": 1.8, "tags": ["ventas", "plan"],
        "thread": [],
    },
    {
        "subject": "El correo de bienvenida llega a spam",
        "description": "Varios usuarios nuevos nos dicen que el email de bienvenida cae en la carpeta de spam de Gmail.",
        "priority": "normal", "category": "Técnico", "requester": 4, "assignee": 1,
        "status": "resolved", "age": 15.0, "tags": ["email", "entregabilidad"],
        "thread": [
            (0, "Afecta a unos diez usuarios de nuestra organización.", False),
            (1, "Hemos añadido SPF y DMARC al dominio de envío. En 24-48 h debería normalizarse.", False),
        ],
    },
    {
        "subject": "Permisos de equipo: no puedo invitar usuarios",
        "description": "El botón de invitación está deshabilitado para mi rol de administrador de equipo.",
        "priority": "high", "category": "Cuenta y acceso", "requester": 5, "assignee": 1,
        "status": "in_progress", "age": 0.6, "tags": ["permisos"],
        "thread": [
            (0, "Nuestro plan permite 25 asientos y solo usamos 12.", False),
            (1, "Es un bug de la última release con los roles heredados. Hay un workaround temporal que te envío por privado.", False),
        ],
    },
    {
        "subject": "Exportar historial de tickets a PDF",
        "description": "Para auditorías necesitamos descargar el historial completo de un ticket en PDF con los comentarios.",
        "priority": "normal", "category": "Solicitud de función", "requester": 6, "assignee": None,
        "status": "open", "age": 5.1, "tags": ["exportación", "feature"],
        "thread": [],
    },
    {
        "subject": "La búsqueda ignora las tildes",
        "description": "Si busco «facturacion» no encuentra tickets con «facturación». Debería ser tolerante a acentos.",
        "priority": "normal", "category": "Técnico", "requester": 3, "assignee": 2,
        "status": "waiting", "age": 7.0, "tags": ["búsqueda", "bug"],
        "thread": [
            (0, "También pasa con la ñ.", False),
            (1, "Necesitamos desplegar el índice con normalización Unicode. ¿Podemos hacerlo en la ventana del jueves?", False),
        ],
    },
    {
        "subject": "Reembolso parcial solicitado",
        "description": "Hemos tenido una incidencia que nos dejó sin servicio medio día. Solicitamos un crédito proporcional.",
        "priority": "normal", "category": "Facturación", "requester": 4, "assignee": 2,
        "status": "resolved", "age": 20.0, "tags": ["reembolso"],
        "thread": [
            (0, "Adjunto el informe de la caída.", False),
            (1, "Aprobado un crédito del 10 % sobre la factura de octubre.", False),
        ],
    },
    {
        "subject": "API: el límite de peticiones es demasiado bajo",
        "description": "Con 60 req/min nuestro sincronizador se queda corto. ¿Podéis subirlo a 300 en el plan actual?",
        "priority": "high", "category": "Técnico", "requester": 5, "assignee": None,
        "status": "open", "age": 0.01, "tags": ["api", "límites"],
        "thread": [],
    },
    {
        "subject": "No recibo las notificaciones push",
        "description": "Desde la actualización de la app móvil no llegan avisos. Los permisos del sistema están concedidos.",
        "priority": "normal", "category": "Técnico", "requester": 6, "assignee": 1,
        "status": "closed", "age": 25.0, "tags": ["notificaciones", "móvil"],
        "thread": [
            (0, "Ocurre en iOS 18 y Android 15.", False),
            (1, "Era un problema del token de dispositivo. Se resuelve al cerrar sesión y volver a entrar.", False),
            (0, "Confirmado, ya funcionan.", False),
        ],
    },
    {
        "subject": "Cambio de plan de Pro a Enterprise",
        "description": "Queremos subir de plan a mitad de ciclo. ¿Cómo se prorratea el importe?",
        "priority": "normal", "category": "Consulta general", "requester": 3, "assignee": 1,
        "status": "in_progress", "age": 1.2, "tags": ["plan", "ventas"],
        "thread": [
            (0, "Somos 18 usuarios activos.", False),
            (1, "Te preparo una propuesta con prorrateo y las condiciones de SSO.", False),
        ],
    },
    {
        "subject": "Adjunto corrupto al descargar", "equipment": "Portátil Elena",
        "description": "Un PDF que subimos la semana pasada se descarga con 0 bytes. El resto de adjuntos está bien.",
        "priority": "high", "category": "Técnico", "requester": 4, "assignee": 2,
        "status": "resolved", "age": 11.0, "tags": ["adjuntos", "bug"],
        "thread": [
            (0, "Es el informe trimestral, lo necesitamos para mañana.", False),
            (1, "Recuperado desde la copia de seguridad. Ya puedes descargarlo.", False),
        ],
    },
    {
        "subject": "Solicitud de demo para nuestro equipo",
        "description": "Nos gustaría una demo de 30 minutos para el equipo de operaciones la próxima semana.",
        "priority": "low", "category": "Consulta general", "requester": 5, "assignee": 2,
        "status": "waiting", "age": 2.2, "tags": ["ventas", "demo"],
        "thread": [
            (0, "Preferiblemente martes o miércoles por la mañana.", False),
            (1, "Te he propuesto dos huecos por correo. Quedo a la espera de confirmación.", False),
        ],
    },
    {
        "subject": "Error al generar el informe mensual",
        "description": "El informe de noviembre se queda en «generando» indefinidamente. Necesitamos los datos para la reunión del lunes.",
        "priority": "urgent", "category": "Técnico", "requester": 6, "assignee": 1,
        "status": "in_progress", "age": 0.05, "tags": ["informes", "bug", "urgente"],
        "thread": [
            (0, "Lo he reintentado tres veces.", False),
            (1, "El job está bloqueado por un registro huérfano. Lo estamos liberando manualmente.", False),
        ],
    },
    {
        "subject": "Actualizar datos de facturación",
        "description": "Hemos cambiado de razón social. Adjunto escritura y nuevo CIF.",
        "priority": "low", "category": "Facturación", "requester": 3, "assignee": 2,
        "status": "closed", "age": 30.0, "tags": ["facturación"],
        "thread": [
            (1, "Datos actualizados. Confirmado con el equipo financiero.", False),
        ],
    },
    {
        "subject": "El widget no carga en Safari",
        "description": "El widget embebido muestra una pantalla en blanco en Safari 18. En Chrome funciona.",
        "priority": "normal", "category": "Técnico", "requester": 4, "assignee": None,
        "status": "open", "age": 1.2, "tags": ["bug", "widget"],
        "thread": [],
    },
    {
        "subject": "Pregunta sobre retención de datos",
        "description": "¿Cuánto tiempo conserváis los tickets cerrados y los adjuntos asociados?",
        "priority": "normal", "category": "Consulta general", "requester": 5, "assignee": 1,
        "status": "closed", "age": 33.0, "tags": ["legal", "privacidad"],
        "thread": [
            (0, "Necesitamos saberlo para nuestra política interna.", False),
            (1, "Los tickets cerrados se conservan 24 meses y los adjuntos 12, salvo pacto de retención. Te envío el DPA.", False),
        ],
    },
    {
        "subject": "Agradecimiento por la rápida resolución",
        "description": "Solo quería agradecer a Diego la rapidez con la incidencia de ayer. Excelente soporte.",
        "priority": "low", "category": "Consulta general", "requester": 6, "assignee": 2,
        "status": "closed", "age": 40.0, "tags": [],
        "thread": [
            (1, "¡Gracias a ti por la paciencia! Cualquier cosa, aquí estamos.", False),
        ],
    },
]

COMMENT_LABELS = {
    "status": {
        "open": "Abierto",
        "in_progress": "En progreso",
        "waiting": "En espera",
        "resolved": "Resuelto",
        "closed": "Cerrado",
    }
}


def seed_demo() -> None:
    conn = connect()
    try:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            return
        now = utcnow()
        created_iso = iso(now)

        user_ids: dict[str, int] = {}
        with conn:
            company_id = tenants.first_company_id(conn)
            conn.execute(
                "INSERT INTO settings (company_id, key, value) VALUES (?, 'site_name', ?) "
                "ON CONFLICT(company_id, key) DO NOTHING",
                (company_id, config.APP_NAME),
            )
            conn.execute(
                "INSERT INTO settings (company_id, key, value) VALUES (?, 'support_email', ?) "
                "ON CONFLICT(company_id, key) DO NOTHING",
                (company_id, config.SUPPORT_EMAIL),
            )
            conn.execute(
                "INSERT INTO settings (company_id, key, value) VALUES (?, 'auto_assign', '0') "
                "ON CONFLICT(company_id, key) DO NOTHING",
                (company_id,),
            )

            for index_u, (email, name, password, role, title, color) in enumerate(USERS):
                cur = conn.execute(
                    "INSERT INTO users (company_id, email, name, password_hash, role, title, "
                    "avatar_color, is_active, is_superadmin, email_verified, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, 1, ?)",
                    (
                        company_id,
                        email,
                        name,
                        hash_password(password),
                        role,
                        title,
                        color,
                        1 if index_u == 0 else 0,
                        created_iso,
                    ),
                )
                user_ids[email] = cur.lastrowid

            category_ids: dict[str, int] = {}
            for name, description, color, order in CATEGORIES:
                cur = conn.execute(
                    "INSERT INTO categories (company_id, name, description, color, sort_order, "
                    "is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (company_id, name, description, color, order, created_iso),
                )
                category_ids[name] = cur.lastrowid

            for priority, (name, first, resolution) in POLICIES.items():
                conn.execute(
                    "INSERT INTO sla_policies (company_id, priority, name, first_response_minutes, "
                    "resolution_minutes, is_active, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (company_id, priority, name, first, resolution, created_iso),
                )

            requester_emails = [u[0] for u in USERS if u[3] == "requester"]
            staff_emails = [u[0] for u in USERS if u[3] in ("admin", "agent")]
            admin_id = user_ids["admin@ticketsfix.app"]
            sofia_id = user_ids["sofia@ticketsfix.app"]

            client_ids: dict[str, int] = {}
            client_by_requester: dict[str, int] = {}
            for spec in CLIENTS:
                requester_id = user_ids.get(spec["requester_email"])
                cur = conn.execute(
                    "INSERT INTO clients (company_id, name, contact_name, phone, email, "
                    "address, notes, requester_id, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        company_id,
                        spec["name"],
                        spec["contact_name"],
                        spec["phone"],
                        spec["email"],
                        spec["address"],
                        spec["notes"],
                        requester_id,
                        created_iso,
                        created_iso,
                    ),
                )
                client_ids[spec["name"]] = int(cur.lastrowid)
                if requester_id:
                    client_by_requester[spec["requester_email"]] = int(cur.lastrowid)

            equipment_ids: dict[str, int] = {}
            for client_name, name, kind, brand, model, serial in EQUIPMENT:
                tag = tenants.next_equipment_tag(conn, company_id)
                cur = conn.execute(
                    "INSERT INTO equipment (company_id, client_id, asset_tag, name, kind, "
                    "brand, model, serial_number, status, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)",
                    (
                        company_id,
                        client_ids[client_name],
                        tag,
                        name,
                        kind,
                        brand,
                        model,
                        serial,
                        created_iso,
                        created_iso,
                    ),
                )
                equipment_ids[name] = int(cur.lastrowid)

            notif_sources: list[tuple[int, str, int, str]] = []
            tag_cache: dict[str, int] = {}

            for index, spec in enumerate(TICKETS):
                requester_email = USERS[spec["requester"]][0]
                requester_id = user_ids[requester_email]
                assignee_id = (
                    user_ids[USERS[spec["assignee"]][0]]
                    if spec["assignee"] is not None
                    else None
                )
                first_min, resolution_min = POLICIES[spec["priority"]][1:]
                created = now - timedelta(days=spec["age"], hours=RNG.randint(0, 6))
                response_due = created + timedelta(minutes=first_min)
                resolution_due = created + timedelta(minutes=resolution_min)

                ref = tenants.next_ticket_ref(conn, company_id)
                client_id = client_by_requester.get(requester_email)
                equipment_id = equipment_ids.get(spec.get("equipment") or "")
                cur = conn.execute(
                    "INSERT INTO tickets (company_id, ref, subject, description, status, priority, "
                    "source, category_id, client_id, equipment_id, requester_id, assignee_id, "
                    "created_at, updated_at, last_activity_at, response_due_at, resolution_due_at, "
                    "tags_cache) VALUES (?, ?, ?, ?, ?, ?, 'web', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]')",
                    (
                        company_id,
                        ref,
                        spec["subject"],
                        spec["description"],
                        spec["status"],
                        spec["priority"],
                        category_ids[spec["category"]],
                        client_id,
                        equipment_id,
                        requester_id,
                        assignee_id,
                        iso(created),
                        iso(created),
                        iso(created),
                        iso(response_due),
                        iso(resolution_due),
                    ),
                )
                ticket_id = cur.lastrowid

                tags = []
                for raw in spec["tags"]:
                    tag = raw.strip().lower()
                    if tag in tag_cache:
                        tag_id = tag_cache[tag]
                    else:
                        conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag,))
                        tag_id = conn.execute(
                            "SELECT id FROM tags WHERE name = ?", (tag,)
                        ).fetchone()["id"]
                        tag_cache[tag] = tag_id
                    conn.execute(
                        "INSERT OR IGNORE INTO ticket_tags (ticket_id, tag_id) VALUES (?, ?)",
                        (ticket_id, tag_id),
                    )
                    tags.append(tag)
                conn.execute(
                    "UPDATE tickets SET tags_cache = ? WHERE id = ?",
                    (json.dumps(tags, ensure_ascii=False), ticket_id),
                )

                events: list[tuple[str, str, str | None, str | None, str | None, dict, object]] = []
                status = spec["status"]
                resolved_at = None
                closed_at = None
                first_response_at = None

                if status in ("resolved", "closed"):
                    resolved = created + timedelta(
                        hours=RNG.uniform(1.5, resolution_min / 60 * 1.15)
                    )
                    resolved_at = resolved
                    if status == "closed":
                        closed_at = resolved + timedelta(hours=RNG.uniform(0.5, 30))
                    first_response_at = None

                active_comment_time = created
                staff_replied = first_response_at is not None

                for kind, body, internal in spec["thread"]:
                    active_comment_time = active_comment_time + timedelta(
                        minutes=RNG.uniform(10, 180)
                    )
                    if kind == 0:
                        author_id = requester_id
                    elif kind == 1 and assignee_id:
                        author_id = assignee_id
                    else:
                        author_id = sofia_id if assignee_id != sofia_id else admin_id
                    if status in ("resolved", "closed") and active_comment_time > (
                        resolved_at or now
                    ):
                        active_comment_time = (resolved_at or now) - timedelta(minutes=30)
                    active_comment_time = min(active_comment_time, now - timedelta(minutes=5))
                    if author_id != requester_id and not internal and first_response_at is None:
                        first_response_at = active_comment_time
                    conn.execute(
                        "INSERT INTO comments (ticket_id, author_id, body, is_internal, "
                        "created_at) VALUES (?, ?, ?, ?, ?)",
                        (ticket_id, author_id, body, 1 if internal else 0, iso(active_comment_time)),
                    )
                    events.append(
                        (
                            "comment_added", "created", None, None, None,
                            {"internal": internal}, active_comment_time,
                        )
                    )

                if status in ("resolved", "closed") and first_response_at is None:
                    first_response_at = created + timedelta(
                        minutes=RNG.uniform(5, max(10, first_min * 0.8))
                    )

                if assignee_id:
                    events.append(
                        (
                            "created", "created", None, None, None,
                            {"ref": ref, "subject": spec["subject"]}, created,
                        )
                    )
                    events.append(
                        (
                            "assignee_changed", "created", "assignee_id", None,
                            conn.execute(
                                "SELECT name FROM users WHERE id = ?", (assignee_id,)
                            ).fetchone()["name"],
                            {}, created + timedelta(minutes=RNG.randint(3, 40)),
                        )
                    )
                else:
                    events.append(
                        (
                            "created", "created", None, None, None,
                            {"ref": ref, "subject": spec["subject"]}, created,
                        )
                    )

                if status in ("in_progress", "waiting", "resolved", "closed"):
                    events.append(
                        (
                            "status_changed", "created", "status", "open",
                            "in_progress", {}, created + timedelta(minutes=RNG.randint(10, 120)),
                        )
                    )
                if status == "waiting":
                    events.append(
                        (
                            "status_changed", "created", "status", "in_progress",
                            "waiting", {}, created + timedelta(days=1),
                        )
                    )
                if resolved_at:
                    events.append(
                        (
                            "status_changed", "created", "status",
                            "in_progress" if status != "open" else "open",
                            "resolved", {}, resolved_at,
                        )
                    )
                if closed_at:
                    events.append(
                        (
                            "status_changed", "created", "status", "resolved",
                            "closed", {}, closed_at,
                        )
                    )

                events.sort(key=lambda item: item[6])
                for event in events:
                    conn.execute(
                        "INSERT INTO ticket_events (ticket_id, actor_id, type, field, "
                        "old_value, new_value, meta, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            ticket_id,
                            requester_id if event[0] == "created" else (assignee_id or admin_id),
                            event[0],
                            event[2],
                            event[3],
                            event[4],
                            json.dumps(event[5], ensure_ascii=False),
                            iso(event[6]),
                        ),
                    )

                last_activity = active_comment_time
                if resolved_at:
                    last_activity = max(last_activity, resolved_at)
                if closed_at:
                    last_activity = max(last_activity, closed_at)
                conn.execute(
                    "UPDATE tickets SET updated_at = ?, last_activity_at = ?, "
                    "first_response_at = ?, resolved_at = ?, closed_at = ? WHERE id = ?",
                    (
                        iso(last_activity),
                        iso(last_activity),
                        iso(first_response_at) if first_response_at else None,
                        iso(resolved_at) if resolved_at else None,
                        iso(closed_at) if closed_at else None,
                        ticket_id,
                    ),
                )

                if status in ("open", "in_progress", "waiting") and index < 8:
                    notif_sources.append((ticket_id, ref, spec["requester"], spec["subject"]))

            for n, (ticket_id, ref, _requester, subject) in enumerate(notif_sources[:5]):
                conn.execute(
                    "INSERT INTO notifications (user_id, ticket_id, type, message, is_read, "
                    "created_at) VALUES (?, ?, 'ticket_created', ?, ?, ?)",
                    (
                        admin_id,
                        ticket_id,
                        f"Nuevo ticket {ref}: {subject}",
                        1 if n > 1 else 0,
                        iso(now - timedelta(hours=n + 1)),
                    ),
                )
            for n, (ticket_id, ref, _requester, subject) in enumerate(notif_sources[:4]):
                conn.execute(
                    "INSERT INTO notifications (user_id, ticket_id, type, message, is_read, "
                    "created_at) VALUES (?, ?, 'assigned', ?, ?, ?)",
                    (
                        sofia_id,
                        ticket_id,
                        f"Se te ha asignado el ticket {ref}: {subject}",
                        1 if n > 0 else 0,
                        iso(now - timedelta(hours=n + 2)),
                    ),
                )

            outbox_items = [
                (
                    "cliente@ticketsfix.app",
                    "[TCK-00001] Hemos recibido tu solicitud",
                    "Hola Carla,\n\nHemos registrado tu ticket TCK-00001: No puedo iniciar sesión con SSO.\n"
                    "Prioridad alta. Te responderemos en menos de 2 horas.\n\n— Equipo de soporte",
                    iso(now - timedelta(hours=9)),
                ),
                (
                    "luis@nimbus.io",
                    "[TCK-00002] Ticket resuelto",
                    "Hola Luis,\n\nTu ticket TCK-00002 (Factura duplicada) se ha resuelto. "
                    "El reembolso se verá reflejado en 3-5 días hábiles.\n\n— Equipo de soporte",
                    iso(now - timedelta(days=5)),
                ),
                (
                    "elena@vertex.dev",
                    "[TCK-00007] Cobro pendiente",
                    "Hola Elena,\n\nEstamos revisando el cobro recurrente. Te contactaremos hoy "
                    "con una actualización.\n\n— Equipo de soporte",
                    iso(now - timedelta(hours=2)),
                ),
            ]
            for to_email, subject, body, sent_at in outbox_items:
                conn.execute(
                    "INSERT INTO email_outbox (company_id, to_email, subject, body, status, created_at) "
                    "VALUES (?, ?, ?, ?, 'sent', ?)",
                    (company_id, to_email, subject, body, sent_at),
                )
    finally:
        conn.close()
