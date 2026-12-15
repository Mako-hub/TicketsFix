# TicketsFix

**Sistema de tickets de soporte completo, verificado y listo para usar.**
FastAPI + SQLite + una SPA sin dependencias externas. Sin frameworks de frontend, sin ORM, sin paso de build.

> *"Soporte que no se pierde entre correos."*

---

## Capturas

| Panel | Ticket |
| --- | --- |
| ![Panel](docs/screenshots/dashboard.png) | ![Ticket](docs/screenshots/ticket.png) |

| Tickets | Acceso |
| --- | --- |
| ![Tickets](docs/screenshots/tickets.png) | ![Login](docs/screenshots/login.png) |

| Ajustes | Modo oscuro |
| --- | --- |
| ![Ajustes](docs/screenshots/settings.png) | ![Modo oscuro](docs/screenshots/dark.png) |

---

## Qué incluye

### Producto
- **Clientes y equipamiento de clientes**: modelo pensado para servicios técnicos (unipersonales o con equipo). Los clientes son personas o empresas con sus propios equipos (hardware: monitores, impresoras, escáneres, laptops, etc.). Al abrir un ticket se asocia al cliente y al equipo afectado con alta inline.
- **Lector de códigos de barras y etiquetas QR**: escaneo con cámara del móvil/portátil o pistola USB/Bluetooth, etiquetas imprimibles con QR directo al equipo y consulta inteligente.
- **Multiempresa (multi-tenant)**: aislamiento estricto por `company_id`.
- **Multilenguaje (5 idiomas)**: Español, English, Français, Italiano, Deutsch con detección automática del navegador.
- **Ciclo de vida completo**: `abierto → en progreso → en espera → resuelto → cerrado`, con reapertura y validación de transiciones.
- **Prioridades** (`baja`, `normal`, `alta`, `urgente`) y **categorías** configurables con color y orden.
- **SLA real**: primera respuesta y resolución por prioridad, congelados por ticket al crearlo. Estado calculado en vivo (`en plazo`, `en riesgo`, `incumplido`, `cumplido`).
- **Asignación** a agentes, vista "mis tickets", "sin asignar" y "vencidos", con asignación automática opcional al agente con menos carga.
- **Conversación** con respuestas públicas y notas internas (ocultas al cliente).
- **Adjuntos** con límite de tamaño, lista blanca de extensiones/MIME y descarga autenticada.
- **Acciones masivas**: asignar, cambiar estado o prioridad sobre varios tickets.
- **Búsqueda global** y filtros combinables (texto, estado, prioridad, categoría, agente) con URL compartible.
- **Panel de métricas**: KPIs, volumen de 14 días, distribución por estado, carga del equipo, cumplimiento de SLA y tickets críticos.
- **Bandeja de notificaciones** en la app + **envío real de correo por SMTP** (verificación, invitaciones, restablecimiento y avisos de ticket), con copia registrada en el outbox.
- **Auditoría**: cada cambio queda registrado con actor, campo, valor anterior y nuevo.
- **Roles**: `admin`, `agent`, `requester`. El cliente solo ve sus propios tickets (404 en lugar de 403 para no filtrar existencia).
- **Perfil**: edición de nombre/puesto y cambio de contraseña (cierra las demás sesiones).
- **Administración**: usuarios, categorías, políticas SLA, ajustes generales, outbox y registro de actividad.

### Interfaz
- SPA con rutas por hash, sin build ni dependencias de JS.
- Tema claro/oscuro persistente, tipografía **Inter** autoalojada.
- Diseño responsive (escritorio, tablet, móvil con menú lateral).
- Accesibilidad: landmarks, `aria-*`, foco visible, skip link, diálogos con trampa de foco, contraste AA.
- Estados de carga (skeletons), vacíos, errores y toasts.
- Animaciones sutiles respetando `prefers-reduced-motion`.

### Seguridad
- Contraseñas **PBKDF2-SHA256** (260 000 iteraciones, sal por usuario, comparación en tiempo constante).
- Sesiones opacas en base de datos, cookie `HttpOnly`, `SameSite=Lax` y `Secure` opcional.
- **CSRF** por doble envío (`X-CSRF-Token` + token de sesión) en todos los métodos de escritura.
- Comprobación de `Origin` y limitación de intentos de acceso (8 / 10 min por IP + email).
- Cabeceras `CSP`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`.
- Consultas siempre parametrizadas; HTML del cliente escapado por defecto.
- Adjuntos guardados fuera de `static/` y servidos solo a usuarios con acceso al ticket.

---

## Inicio rápido

```bash
./run.sh
```

Abre <http://127.0.0.1:8000>. La primera ejecución crea el entorno virtual, instala dependencias, genera la base de datos y carga la demo.

### Cuentas de demostración

| Rol | Email | Contraseña |
| --- | --- | --- |
| Administrador | `admin@ticketsfix.app` | `Admin123!` |
| Agente | `sofia@ticketsfix.app` | `Agent123!` |
| Agente | `diego@ticketsfix.app` | `Agent123!` |
| Cliente | `cliente@ticketsfix.app` | `Client123!` |
| Cliente | `luis@nimbus.io` | `Demo123!` |
| Cliente | `elena@vertex.dev` | `Demo123!` |
| Cliente | `marcos@lumen.co` | `Demo123!` |

En la pantalla de acceso puedes pulsar una cuenta para rellenar las credenciales.

### Arranque manual

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload
```

---

## Pruebas

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

La suite usa una base de datos temporal aislada y cubre: acceso y sesión, CSRF, permisos por rol, aislamiento de clientes, ciclo de vida y auditoría, comentarios internos, adjuntos (subida, descarga y rechazo), acciones masivas, administración de usuarios/categorías/SLA/ajustes, notificaciones, cabeceras de seguridad y perfil.

```
49 passed, 1 skipped
```

El test omitido solo se salta si la demo no contiene tickets resueltos del cliente; con la semilla por defecto se ejecuta.

Además se validó la interfaz de extremo a extremo con Chromium (Playwright): acceso, panel, listado y filtros, detalle, creación, comentario, cambios de estado/prioridad, tema oscuro, equipo, ajustes, perfil, notificaciones y vista móvil, sin errores de JavaScript ni peticiones fallidas.

---

## Estructura

```
.
├── app/
│   ├── main.py            # App factory, middleware, estáticos, arranque
│   ├── config.py          # Configuración por variables de entorno
│   ├── db.py              # Conexión SQLite, helpers, migración del esquema
│   ├── security.py        # Hash de contraseñas, sesiones, tokens
│   ├── deps.py            # Dependencias: usuario actual, guards por rol
│   ├── models.py          # Validación de entrada (Pydantic)
│   ├── sla.py             # Cálculo de objetivos de servicio
│   ├── seed.py            # Demo determinista (42): 7 usuarios, 28 tickets
│   ├── routers/
│   │   ├── auth.py        # Acceso, perfil, contraseña
│   │   ├── tickets.py     # Tickets, comentarios, adjuntos, acciones masivas
│   │   ├── dashboard.py   # Métricas y notificaciones
│   │   └── admin.py       # Usuarios, categorías, SLA, ajustes, outbox, salud
│   └── services/
│       ├── tickets.py     # Reglas de negocio y transiciones
│       ├── stats.py       # Agregados del panel
│       ├── activity.py    # Eventos de auditoría y notificaciones
│       └── serializers.py # Forma pública de los datos
├── static/
│   ├── index.html         # Shell, sprite SVG, contenedores
│   ├── css/app.css        # Sistema de diseño completo
│   ├── fonts/             # Inter variable autoalojada
│   └── js/
│       ├── app.js         # Shell, router, tema, búsqueda, sesión
│       ├── api.js         # Cliente HTTP con CSRF
│       ├── store.js       # Estado compartido
│       ├── ui.js          # Helpers de UI y formato
│       └── views/         # login, dashboard, tickets, ticket, compose,
│                          # users, settings, profile
├── tests/                 # pytest + TestClient
├── deploy/                # Instalador Oracle/VPS, systemd, Caddy, backups
├── schema.sql             # Modelo de datos
├── run.sh                 # Arranque en un comando
└── requirements*.txt
```

---

## API

Todas las rutas viven bajo `/api`. Las respuestas de error usan `{"detail": "..."}`.

### Autenticación
| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/public/config` | Nombre del sitio, modo demo, cuentas de ejemplo |
| `POST` | `/auth/login` | Inicia sesión y devuelve usuario + token CSRF |
| `POST` | `/auth/logout` | Cierra la sesión actual |
| `GET` | `/auth/me` | Sesión actual |
| `PATCH` | `/auth/profile` | Nombre y puesto |
| `POST` | `/auth/password` | Cambio de contraseña |

### Tickets
| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/tickets` | Lista con filtros, orden y paginación |
| `POST` | `/tickets` | Crea un ticket (SLA calculado al momento) |
| `GET` | `/tickets/{id}` | Detalle con comentarios, eventos y adjuntos |
| `PATCH` | `/tickets/{id}` | Estado, prioridad, categoría, agente, etiquetas |
| `POST` | `/tickets/{id}/comments` | Comentario público o nota interna |
| `POST` | `/tickets/{id}/attachments` | Sube hasta 5 archivos |
| `GET` | `/attachments/{id}` | Descarga autenticada |
| `POST` | `/tickets/bulk` | Acción masiva (`assign_me`, `status`, `priority`, …) |

Filtros de `/tickets`: `q`, `status`, `priority`, `category_id`, `assignee_id`, `view` (`mine`, `unassigned`, `overdue`), `sort`, `page`, `per_page`.

### Panel y administración
| Método | Ruta | Rol |
| --- | --- | --- |
| `GET` | `/dashboard` | staff |
| `GET` | `/meta` | autenticado |
| `GET` | `/notifications` · `POST /notifications/read` | autenticado |
| `GET/POST` | `/users` · `PATCH/DELETE /users/{id}` | admin |
| `GET/POST` | `/categories` · `PATCH/DELETE /categories/{id}` | lectura: autenticado · escritura: admin |
| `GET` | `/sla-policies` · `PUT /sla-policies/{priority}` | admin |
| `GET/PUT` | `/settings` | admin |
| `GET` | `/admin/outbox` · `/admin/activity` | admin |
| `GET` | `/health` | público |

---

## Despliegue en producción

Incluye un instalador para Ubuntu 24.04 pensado para **Oracle Cloud Always Free** (o cualquier VPS):

```bash
sudo bash deploy/install.sh
```

Configura el usuario de sistema, el entorno virtual, systemd, Caddy con HTTPS automático, el firewall, el primer administrador y backups diarios de SQLite y adjuntos.

Guía completa, paso a paso: **[deploy/README.md](deploy/README.md)**.

## Configuración

| Variable | Por defecto | Descripción |
| --- | --- | --- |
| `TF_HOST` / `TF_PORT` | `127.0.0.1` / `8000` | Dirección del servidor (`run.sh`) |
| `TF_DATA_DIR` | `./data` | Directorio de datos |
| `TF_DB` | `$TF_DATA_DIR/tickets.db` | Ruta de la base de datos |
| `TF_UPLOAD_DIR` | `$TF_DATA_DIR/uploads` | Adjuntos |
| `TF_SEED` | `0` | `1` para cargar la demo si la base está vacía |
| `TF_DEMO` | `0` | `1` para mostrar cuentas demo en el acceso |
| `TF_COOKIE_SECURE` | `0` | `1` para exigir HTTPS en la cookie |
| `TF_SESSION_DAYS` | `7` | Duración de la sesión |

Para una instalación limpia: `TF_SEED=0 TF_DEMO=0 ./run.sh` y crea el primer administrador desde la API o la base de datos.

---

## Decisiones de diseño

- **SQLite sin ORM**: el esquema es explícito, las consultas están a la vista y el despliegue es un solo archivo. `PRAGMA journal_mode=WAL` y claves foráneas activas.
- **SLA congelado por ticket**: cambiar una política no reescribe el pasado; cada ticket conserva el objetivo con el que nació.
- **404 para tickets ajenos**: evita revelar la existencia de recursos a clientes.
- **Sin build de frontend**: módulos ES nativos, CSS con custom properties y un único archivo de diseño. Se sirve tal cual.
- **Correo real por SMTP**: si `TF_SMTP_HOST` está configurado, el mensaje se entrega por SMTP (SSL/STARTTLS); el outbox guarda siempre una copia de cada envío para auditarlo.
- **Demo determinista**: semilla 42 para que las métricas y capturas sean reproducibles.

## Notas técnicas

- **Correo**: funciona de serie; solo hace falta completar las variables `TF_SMTP_*` para que salga a Internet. Sin configurar, cada mensaje queda registrado en el outbox (nunca se pierde).
- Los adjuntos se guardan en disco local junto a los datos, con límite de tamaño y lista blanca de extensiones.
- Las notificaciones se refrescan por sondeo cada 60 s.

---

Hecho con FastAPI, SQLite y JavaScript a mano. Sin dependencias de frontend.

## AUTOR

[https://makotech.ch](https://makotech.ch)
