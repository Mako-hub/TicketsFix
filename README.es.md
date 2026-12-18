# TicketsFix

🌐 [English](README.md) · **Español** · [Deutsch](README.de.md) · [Français](README.fr.md) · [Italiano](README.it.md)

**Sistema de tickets de soporte multiempresa, verificado y listo para producción.**
FastAPI + SQLite (WAL) + SPA vanilla ES-modules sin dependencias externas, sin ORM y sin paso de build. Parte del ecosistema **[makotech.ch](https://makotech.ch)**.

> *"Soporte que no se pierde entre correos."*

---

## Capturas

| Panel | Ticket |
| --- | --- |
| ![Panel](docs/screenshots/dashboard-v6.png) | ![Ticket](docs/screenshots/ticket-v5.png) |

| Tickets | Acceso |
| --- | --- |
| ![Tickets](docs/screenshots/tickets-v6.png) | ![Login](docs/screenshots/login-v2.png) |

| Ajustes (Modo claro) | Clientes y Equipos |
| --- | --- |
| ![Ajustes](docs/screenshots/settings-light-v4.png) | ![Clientes y Equipos](docs/screenshots/clients-v4.png) |

| Equipamiento | Nuevo ticket |
| --- | --- |
| ![Equipamiento](docs/screenshots/equipment-v1.png) | ![Nuevo ticket](docs/screenshots/composer-v1.png) |

---

## Qué incluye

### Producto
- **Clientes y equipamiento de clientes**: modelo diseñado para servicios técnicos (unipersonales o con equipo). Cada cliente agrupa su propio hardware (monitores, impresoras, escáneres, portátiles, etc.) y al crear un ticket se vinculan cliente y equipo con alta inline.
- **Integración nativa con ProntoFix**: cada equipo puede guardar su ID de 9 dígitos de **ProntoFix** (`123 456 789`), con botón de conexión remota en 1 clic (`prontofix://connect/<ID>?ticket=<REF>`) desde el ticket y la ficha del cliente.
- **Lector de códigos de barras y etiquetas QR**: escaneo con cámara del móvil/portátil o pistola USB/Bluetooth, etiquetas imprimibles con QR directo al equipo y consulta de catálogo.
- **Multiempresa (multi-tenant)**: aislamiento estricto por `company_id` con panel de plataforma `/api/platform/*` para superadministración y portal opcional de registro de clientes por empresa (`/#/join/<slug>`).
- **Multilenguaje (5 idiomas)**: Español, English, Deutsch, Français e Italiano con detección automática del navegador (`Auto`) y paridad verificada en tests.
- **Ciclo de vida completo**: `abierto → en progreso → en espera → resuelto → cerrado`, con reapertura y validación de transiciones.
- **Prioridades** (`baja`, `normal`, `alta`, `urgente`) y **categorías** configurables con color y orden.
- **SLA real**: primera respuesta y resolución por prioridad, congelados por ticket al crearlo. Estado calculado en vivo (`en plazo`, `en riesgo`, `incumplido`, `cumplido`).
- **Asignación** a agentes, vistas "mis tickets", "sin asignar" y "vencidos", con asignación automática opcional al agente con menos carga.
- **Conversación** con respuestas públicas y notas internas (ocultas al cliente).
- **Adjuntos** con límite de tamaño (10 MB, máx. 5 por envío), lista blanca de extensiones/MIME y descarga autenticada.
- **Acciones masivas**: asignar, cambiar estado o prioridad sobre varios tickets y exportación CSV segura contra inyección de fórmulas.
- **Búsqueda global** y filtros combinables (texto, estado, prioridad, categoría, agente) con URL compartible.
- **Panel de métricas**: KPIs, volumen de 14 días, distribución por estado, carga del equipo, cumplimiento de SLA y tickets críticos.
- **Notificaciones y correo real por SMTP**: bandeja in-app + envío SMTP HTML/texto (SSL/STARTTLS) en segundo plano (`BackgroundTasks`) con reintentos automáticos, recuperación de pendientes al arrancar y auditoría en `email_outbox` (`queued` / `sent` / `failed`).
- **Auditoría**: cada cambio queda registrado con actor, campo, valor anterior y nuevo.
- **Roles**: `admin`, `agent`, `requester` y `superadmin`. Los clientes solo ven sus propios recursos (`404` en lugar de `403` para no filtrar existencia) y solo el staff puede crear, editar o eliminar equipos.

### Interfaz
- SPA con rutas por hash, sin build ni frameworks JS.
- **Tres temas de interfaz** — consola de fósforo ámbar por defecto (obsidiana `#07090e` + ámbar `#f59e0b`), variante fósforo verde y modo papel claro, persistidos en el navegador — con tipografías **Inter** y **JetBrains Mono** autoalojadas.
- Diseño responsive probado en escritorio (`1366px+`) y móvil (`390px`) sin desbordamiento horizontal.
- Accesibilidad WCAG AA: contraste verificado, landmarks, `aria-*` (`role="tablist"`), foco visible, skip link funcional, filas de tickets navegables por teclado, diálogos con trampa de foco y preservación de foco/cursor al filtrar.
- Estados de carga (skeletons), vacíos, errores y toasts; animaciones respetando `prefers-reduced-motion`.

### Seguridad y operaciones
- Contraseñas **PBKDF2-SHA256** (260 000 iteraciones, sal por usuario, comparación en tiempo constante y protección contra enumeración por timing en login).
- Sesiones opacas en base de datos (tokens almacenados como SHA-256), cookie `HttpOnly`, `SameSite=Lax` y `Secure` en producción.
- **CSRF** por doble envío (`X-CSRF-Token` + token de sesión) en todos los métodos de escritura + comprobación estricta de `Origin`.
- Limitación de intentos de acceso (8 / 10 min por IP + email) y tope independiente de envíos de correo por IP (30 / 10 min en `register`, `join`, `resend`, `forgot`).
- Cabeceras `HSTS`, `CSP` estricta sin CDNs externos (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` y `Permissions-Policy`.
- Swagger (`/docs`, `/openapi.json`) y credenciales demo **deshabilitados por defecto** en arranque directo.
- Consultas siempre parametrizadas; HTML escapado por defecto en cliente (`ui.html`) y servidor (`html.escape`); `Content-Type` saneado contra lista blanca en descargas.
- Logging estructurado + exception handler global para errores `500` sin filtrar trazas.
- **CI en GitHub Actions** (`.github/workflows/ci.yml`): `ruff` + `bandit` + `pytest` en cada push y PR.

---

## Inicio rápido

```bash
./run.sh
```

Abre <http://127.0.0.1:8000>. La primera ejecución crea el entorno virtual, instala dependencias, genera la base de datos y carga la demo local (`TF_SEED=1 TF_DEMO=1`).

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

En la pantalla de acceso (en modo demo) puedes pulsar una cuenta para rellenar las credenciales.

### Arranque manual

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
TF_SEED=1 TF_DEMO=1 .venv/bin/uvicorn app.main:app --reload
```

---

## Pruebas y calidad

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check app tests
.venv/bin/bandit -q -r app -lll
.venv/bin/python -m pytest -v
```

La suite usa una base de datos temporal aislada y cubre: acceso y sesión, CSRF y `Origin`, rate-limiting (`429`), aislamiento multi-tenant y migración legacy, paridad exacta de claves y placeholders en los 5 idiomas, ciclo de vida y auditoría, comentarios internos, adjuntos (subida, límites `413`/máx. 5, descarga y saneado MIME), clientes/equipos/QR/ProntoFix, SLA vencido (`overdue`), verificación y reset de contraseña, SMTP/outbox (`failed`), y ciclo completo de backup/restauración WAL.

```
49 passed, 1 skipped
```

---

## Estructura

```
.
├── .github/workflows/ci.yml   # CI: ruff + bandit + pytest
├── app/
│   ├── main.py                # App factory, middleware de seguridad, logging, estáticos
│   ├── config.py              # Configuración por variables de entorno
│   ├── db.py                  # Conexión SQLite (WAL), migraciones idempotentes (v9)
│   ├── i18n.py                # Localización backend (es, en, fr, it, de)
│   ├── security.py            # PBKDF2-SHA256, sesiones, tokens
│   ├── deps.py                # Dependencias: usuario actual, guards por rol y tenant
│   ├── models.py              # Validación de entrada (Pydantic)
│   ├── sla.py                 # Cálculo de objetivos de servicio
│   ├── seed.py                # Demo determinista (42)
│   ├── routers/
│   │   ├── auth.py            # Acceso, registro, verificación, reset, perfil
│   │   ├── tickets.py         # Tickets, comentarios, adjuntos, acciones masivas, CSV
│   │   ├── clients.py         # Clientes del técnico y vínculo con portal
│   │   ├── equipment.py       # Equipos de clientes, QR/barras, ProntoFix ID
│   │   ├── dashboard.py       # Métricas y notificaciones
│   │   ├── admin.py           # Usuarios, categorías, SLA, ajustes, outbox, salud
│   │   └── platform.py        # Gestión multiempresa (superadmin)
│   └── services/
│       ├── tickets.py         # Reglas de negocio y transiciones
│       ├── clients.py         # Gestión de fichas de clientes
│       ├── tenants.py         # Alta y defaults de empresas
│       ├── mailer.py          # Envío SMTP HTML+texto con reintentos y outbox
│       ├── stats.py           # Agregados del panel
│       ├── activity.py        # Eventos de auditoría y notificaciones
│       └── serializers.py     # Forma pública de los datos
├── static/
│   ├── index.html             # Shell, sprite SVG, contenedores
│   ├── css/app.css            # Sistema de diseño completo (claro/oscuro WCAG AA)
│   ├── fonts/                 # Inter y JetBrains Mono autoalojadas
│   └── js/
│       ├── app.js             # Shell, router, tema, búsqueda, sesión
│       ├── api.js             # Cliente HTTP con CSRF e i18n
│       ├── i18n.js            # Detección automática y carga de idiomas
│       ├── locales/           # es.js, en.js, fr.js, it.js, de.js
│       ├── scanner.js         # Cámara / pistola USB y generación de QR
│       ├── store.js           # Estado compartido
│       ├── ui.js              # Helpers de UI, escape por defecto y deep-link ProntoFix
│       ├── vendor/            # qrcode.min.js y zxing.min.js (sin CDN)
│       └── views/             # login, register, reset, join, dashboard, tickets, ticket,
│                              # compose, clients, equipment, users, settings, profile,
│                              # companies, privacy
├── tests/                     # Suite pytest + TestClient (49 tests)
├── deploy/                    # install.sh, push.sh, backup.sh, restore.sh, create_admin.py
├── schema.sql                 # Modelo de datos SQLite
├── ruff.toml                  # Reglas de lint
├── run.sh                     # Arranque local en un comando
└── requirements*.txt
```

---

## API

Todas las rutas viven bajo `/api`. Las respuestas de error usan `{"detail": "..."}`.

### Autenticación y cuentas
| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/public/config` | Nombre del sitio, estado de registro y modo demo |
| `POST` | `/auth/register` | Alta de nueva empresa y administrador (envía verificación) |
| `POST` | `/auth/join/{slug}` | Registro opcional de cliente en el portal de una empresa |
| `GET` | `/auth/verify` | Verificación de correo electrónico |
| `POST` | `/auth/resend` | Reenvío de correo de verificación |
| `POST` | `/auth/forgot` · `/auth/reset` | Recuperación y restablecimiento de contraseña |
| `POST` | `/auth/login` · `/auth/logout` | Inicio y cierre de sesión (devuelve token CSRF) |
| `GET` | `/auth/me` | Sesión actual |
| `PATCH` | `/auth/profile` · `POST /auth/password` | Edición de perfil y cambio de contraseña |

### Tickets
| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/tickets` | Lista con filtros, orden y paginación |
| `POST` | `/tickets` | Crea un ticket (SLA congelado al momento) |
| `GET` | `/tickets/{id}` | Detalle con comentarios, eventos, equipo y adjuntos |
| `PATCH` | `/tickets/{id}` | Estado, prioridad, categoría, agente, cliente/equipo, etiquetas |
| `POST` | `/tickets/{id}/comments` | Comentario público o nota interna |
| `POST` | `/tickets/{id}/attachments` | Sube hasta 5 archivos (máx. 10 MB c/u) |
| `GET` | `/attachments/{id}` | Descarga autenticada con MIME saneado |
| `POST` | `/tickets/bulk` | Acción masiva (`assign_me`, `status`, `priority`, …) |
| `GET` | `/tickets/export.csv` | Exportación CSV (admin) |

Filtros de `/tickets`: `q`, `status`, `priority`, `category_id`, `client_id`, `assignee`, `tag`, `sla`, `view` (`mine`, `unassigned`, `overdue`), `sort`, `page`, `per_page`.

### Clientes y equipos
| Método | Ruta | Rol |
| --- | --- | --- |
| `GET/POST` | `/clients` · `GET/PATCH/DELETE /clients/{id}` | staff |
| `GET` | `/clients/me` | requester |
| `GET` | `/equipment` · `/equipment/{id}` · `/equipment/lookup` | autenticado (scoped) |
| `POST/PATCH/DELETE` | `/equipment` · `/equipment/{id}` | staff |

### Panel, administración y plataforma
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
| `GET/POST/PATCH/DELETE` | `/platform/companies` | superadmin |
| `GET` | `/health` | público |

---

## Despliegue en producción

Incluye un instalador idempotente para Ubuntu 24.04 pensado para **Oracle Cloud Always Free** (o cualquier VPS):

```bash
sudo bash deploy/install.sh
```

Configura usuario de sistema, entorno virtual, servicio `systemd` endurecido, **Caddy** con HTTPS automático + HSTS + límite de cuerpo `20mb`, firewall, primer administrador, backups diarios verificados con `PRAGMA integrity_check` (`deploy/backup.sh`) y restauración segura para WAL (`deploy/restore.sh`).

Guía completa, paso a paso: **[deploy/README.md](deploy/README.md)**.

## Configuración

| Variable | Por defecto | Descripción |
| --- | --- | --- |
| `TF_HOST` / `TF_PORT` | `127.0.0.1` / `8000` | Dirección del servidor (`run.sh`) |
| `TF_DATA_DIR` | `./data` | Directorio de datos |
| `TF_DB` | `$TF_DATA_DIR/tickets.db` | Ruta de la base de datos |
| `TF_UPLOAD_DIR` | `$TF_DATA_DIR/uploads` | Adjuntos |
| `TF_PUBLIC_URL` | `http://127.0.0.1:8000` | URL pública para enlaces en correos |
| `TF_SUPPORT_EMAIL` | `service@makotech.ch` | Correo de soporte (`Reply-To` y defaults) |
| `TF_SMTP_HOST` / `PORT` / `TLS` / `USER` / `PASSWORD` / `FROM` | *(vacío)* | Configuración SMTP real (SSL/STARTTLS) |
| `TF_SEED` | `0` | `1` para cargar la demo si la base está vacía (`run.sh` lo activa) |
| `TF_DEMO` | `0` | `1` para mostrar cuentas demo en el acceso (`run.sh` lo activa) |
| `TF_COOKIE_SECURE` | `0` | `1` para exigir HTTPS en la cookie |
| `TF_SESSION_DAYS` | `7` | Duración de la sesión |
| `TF_DEBUG` | `0` | `1` para habilitar `/docs`, `/redoc` y `/openapi.json` |
| `TF_LOG_LEVEL` | `INFO` | Nivel de logging de la aplicación |

Para una instalación limpia: `TF_SEED=0 TF_DEMO=0 ./run.sh` y crea el primer administrador con `deploy/create_admin.py` o desde `/api/auth/register`.

---

## Decisiones de diseño

- **SQLite sin ORM**: el esquema es explícito, las consultas están a la vista y el despliegue es un solo archivo. `PRAGMA journal_mode=WAL`, `busy_timeout=15000` y claves foráneas activas.
- **SLA congelado por ticket**: cambiar una política no reescribe el pasado; cada ticket conserva el objetivo con el que nació.
- **404 para recursos ajenos**: evita revelar la existencia de tickets, clientes o equipos entre empresas o usuarios.
- **Sin build de frontend**: módulos ES nativos, CSS con custom properties y cero dependencias externas en ejecución.
- **Correo real por SMTP**: si `TF_SMTP_HOST` está configurado, el mensaje se entrega en segundo plano por SMTP (SSL/STARTTLS) con reintentos; el outbox guarda siempre una copia para auditarlo.
- **Demo determinista**: semilla 42 para que las métricas y pruebas sean reproducibles.

## Notas técnicas

- **Correo**: funciona de serie; solo hace falta completar las variables `TF_SMTP_*` para que salga a Internet. Sin configurar, cada mensaje queda registrado en el outbox (nunca se pierde).
- Los adjuntos se guardan en disco local junto a los datos, con límite de tamaño (10 MB, 5 por envío) y lista blanca de extensiones/MIME.
- Las notificaciones se refrescan por sondeo cada 60 s.

---

Hecho con FastAPI, SQLite y JavaScript a mano. Sin dependencias de frontend.

## AUTOR

[https://makotech.ch](https://makotech.ch)
