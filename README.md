# TicketsFix

🌐 **English** · [Español](README.es.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Italiano](README.it.md)

**Multi-tenant IT support ticketing system — verified and production-ready.**
FastAPI + SQLite (WAL) + vanilla ES-module SPA with zero frontend dependencies, zero ORM, and zero build step. Part of the **[makotech.ch](https://makotech.ch)** ecosystem.

> *"Support that never gets lost between emails."*

---

## Screenshots

| Dashboard | Ticket |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard-v6.png) | ![Ticket](docs/screenshots/ticket-v5.png) |

| Tickets | Sign in |
| --- | --- |
| ![Tickets](docs/screenshots/tickets-v6.png) | ![Login](docs/screenshots/login-v2.png) |

| Settings (Light mode) | Clients & Hardware |
| --- | --- |
| ![Settings](docs/screenshots/settings-light-v4.png) | ![Clients & Hardware](docs/screenshots/clients-v4.png) |

| Equipment tracker | New ticket |
| --- | --- |
| ![Equipment tracker](docs/screenshots/equipment-v1.png) | ![New ticket](docs/screenshots/composer-v1.png) |

---

## What's included

### Product
- **Clients & client equipment**: built for solo IT technicians and growing support teams. Each client groups its own hardware (monitors, printers, scanners, laptops, etc.), and creating a ticket links client and equipment inline.
- **Native ProntoFix integration**: every piece of equipment can store its 9-digit **ProntoFix** ID (`123 456 789`), unlocking 1-click remote assistance (`prontofix://connect/<ID>?ticket=<REF>`) straight from the ticket and the client card.
- **Barcode scanner & QR labels**: scan via phone/laptop camera or USB/Bluetooth handheld scanner, print QR asset labels linking directly to the device, and run smart product lookup.
- **Multi-tenant isolation**: strict `company_id` scoping across all queries and mutations, a `/api/platform/*` superadmin console, and an optional self-service client sign-up link per company (`/#/join/<slug>`).
- **5 languages**: English, Español, Deutsch, Français, and Italiano with automatic browser language detection (`Auto`) and test-enforced key & placeholder parity.
- **Full ticket lifecycle**: `open → in_progress → waiting → resolved → closed`, with controlled reopening and transition validation.
- **Priorities & categories**: `low`, `normal`, `high`, `urgent` priorities and customizable categories with color and ordering.
- **Real SLAs**: first-response and resolution targets per priority, frozen on each ticket at creation time and evaluated live (`on_track`, `at_risk`, `breached`, `met`).
- **Assignment & queues**: "my tickets", "unassigned", and "overdue" views, plus optional auto-assignment to the least-loaded agent.
- **Threads**: public replies and internal notes (hidden from clients).
- **Attachments**: 10 MB per file (up to 5 per upload), extension/MIME allowlist, and authenticated downloads.
- **Bulk actions & CSV export**: assign or update status/priority across multiple tickets, plus formula-injection-safe CSV export.
- **Global search & shareable filters**: combine text, status, priority, category, client, and agent filters in the URL.
- **Analytics dashboard**: KPIs, 14-day volume, status breakdown, team workload, SLA compliance, and critical tickets.
- **Notifications & real SMTP email**: in-app inbox + background HTML/plain-text SMTP delivery (SSL/STARTTLS via `BackgroundTasks`) with automatic retries, startup recovery of stale queued mails, and full `email_outbox` audit (`queued` / `sent` / `failed`).
- **Audit trail**: every change records actor, field, old value, and new value.
- **Roles**: `admin`, `agent`, `requester`, and `superadmin`. Cross-tenant or unauthorized IDs return `404` (never leaking existence); only staff can create, edit, or delete equipment.

### Interface
- Hash-routed SPA with zero build step and zero JS framework dependencies.
- **Three interface themes** — amber phosphor console by default (obsidian `#07090e` + amber `#f59e0b`), green phosphor variant, and light paper mode, persisted in the browser — with self-hosted **Inter** & **JetBrains Mono** fonts.
- Responsive layout verified on desktop (`1366px+`) and mobile (`390px`) with zero horizontal overflow.
- WCAG AA accessibility: verified contrast, landmarks, ARIA tabs (`role="tablist"`), visible focus rings, working skip link, keyboard-navigable ticket rows, focus-trapped modals, and preserved input focus/caret while filtering.
- Skeleton loaders, empty states, inline errors, toasts, and `prefers-reduced-motion` support.

### Security & operations
- **PBKDF2-SHA256** passwords (260,000 iterations, per-user salt, constant-time compare, timing-safe login).
- Opaque database sessions (SHA-256 hashed tokens), `HttpOnly`, `SameSite=Lax`, and `Secure` cookie in production.
- Double-submit **CSRF** (`X-CSRF-Token` + session token) on all state-changing routes plus strict `Origin` checks.
- Brute-force protection (8 attempts / 10 min per IP + email) and dedicated outbound email rate limit (30 / 10 min per IP on `register`, `join`, `resend`, `forgot`).
- `HSTS`, strict `CSP` without external CDNs (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, and `Permissions-Policy`.
- Swagger (`/docs`, `/openapi.json`) and demo accounts **disabled by default** on direct startup.
- Parameterized SQL everywhere; auto-escaped HTML on client (`ui.html`) and server (`html.escape`); MIME allowlist enforcement on downloads.
- Structured logging + global `500` exception handler with no stack-trace leakage.
- **GitHub Actions CI** (`.github/workflows/ci.yml`): `ruff` + `bandit` + `pytest` on every push and PR.

---

## Quick start

```bash
./run.sh
```

Open <http://127.0.0.1:8000>. The first run creates the virtual environment, installs dependencies, initializes SQLite, and loads the local demo (`TF_SEED=1 TF_DEMO=1`).

### Demo accounts

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@ticketsfix.app` | `Admin123!` |
| Agent | `sofia@ticketsfix.app` | `Agent123!` |
| Agent | `diego@ticketsfix.app` | `Agent123!` |
| Client | `cliente@ticketsfix.app` | `Client123!` |
| Client | `luis@nimbus.io` | `Demo123!` |
| Client | `elena@vertex.dev` | `Demo123!` |
| Client | `marcos@lumen.co` | `Demo123!` |

In demo mode you can click any account on the sign-in screen to prefill credentials.

### Manual start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
TF_SEED=1 TF_DEMO=1 .venv/bin/uvicorn app.main:app --reload
```

---

## Tests & quality

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check app tests
.venv/bin/bandit -q -r app -lll
.venv/bin/python -m pytest -v
```

The test suite runs against an isolated temporary database and covers: authentication and sessions, CSRF and `Origin`, rate limiting (`429`), multi-tenant isolation and legacy migration, exact 5-language i18n key & placeholder parity, ticket lifecycle and audit trail, internal notes, attachments (upload, `413`/max-5 limits, downloads, MIME sanitization), clients/equipment/QR/ProntoFix, breached SLAs (`overdue`), email verification and password reset, SMTP/outbox (`failed`), and full WAL backup/restore roundtrips.

```
49 passed, 1 skipped
```

---

## Project structure

```
.
├── .github/workflows/ci.yml   # CI: ruff + bandit + pytest
├── app/
│   ├── main.py                # App factory, security middleware, logging, static files
│   ├── config.py              # Environment configuration
│   ├── db.py                  # SQLite (WAL) connection & idempotent migrations (v9)
│   ├── i18n.py                # Backend localization (es, en, fr, it, de)
│   ├── security.py            # PBKDF2-SHA256, sessions, tokens
│   ├── deps.py                # Current user, role & tenant guards
│   ├── models.py              # Pydantic input validation
│   ├── sla.py                 # SLA target evaluation
│   ├── seed.py                # Deterministic demo seed (42)
│   ├── routers/
│   │   ├── auth.py            # Login, register, verify, reset, profile
│   │   ├── tickets.py         # Tickets, comments, attachments, bulk actions, CSV
│   │   ├── clients.py         # Clients & client portal link
│   │   ├── equipment.py       # Client equipment, QR/barcode, ProntoFix ID
│   │   ├── dashboard.py       # Metrics & notifications
│   │   ├── admin.py           # Users, categories, SLA, settings, outbox, health
│   │   └── platform.py        # Multi-tenant company management (superadmin)
│   └── services/
│       ├── tickets.py         # Business rules & state transitions
│       ├── clients.py         # Client records & portal matching
│       ├── tenants.py         # Tenant provisioning & defaults
│       ├── mailer.py          # HTML+text SMTP delivery with retries & outbox
│       ├── stats.py           # Dashboard aggregates
│       ├── activity.py        # Audit events & notifications
│       └── serializers.py     # Public response shapes
├── static/
│   ├── index.html             # App shell, SVG sprite, containers
│   ├── css/app.css            # Complete design system (light/dark WCAG AA)
│   ├── fonts/                 # Self-hosted Inter & JetBrains Mono
│   └── js/
│       ├── app.js             # Shell, router, theme, search, session
│       ├── api.js             # HTTP client with CSRF & i18n
│       ├── i18n.js            # Auto-detection & locale loader
│       ├── locales/           # es.js, en.js, fr.js, it.js, de.js
│       ├── scanner.js         # Camera / USB scanner & QR generation
│       ├── store.js           # Shared state
│       ├── ui.js              # UI helpers, default escaping & ProntoFix deep-link
│       ├── vendor/            # qrcode.min.js & zxing.min.js (no CDN)
│       └── views/             # login, register, reset, join, dashboard, tickets, ticket,
│                              # compose, clients, equipment, users, settings, profile,
│                              # companies, privacy
├── tests/                     # pytest + TestClient (49 tests)
├── deploy/                    # install.sh, push.sh, backup.sh, restore.sh, create_admin.py
├── schema.sql                 # SQLite schema
├── ruff.toml                  # Lint rules
├── run.sh                     # Single-command local launcher
└── requirements*.txt
```

---

## API

All endpoints live under `/api`. Error responses follow `{"detail": "..."}`.

### Authentication & accounts
| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/public/config` | Site name, registration status, and demo mode |
| `POST` | `/auth/register` | Create a new company and admin (sends verification) |
| `POST` | `/auth/join/{slug}` | Optional client self-registration for a company portal |
| `GET` | `/auth/verify` | Email verification |
| `POST` | `/auth/resend` | Resend verification email |
| `POST` | `/auth/forgot` · `/auth/reset` | Password recovery and reset |
| `POST` | `/auth/login` · `/auth/logout` | Sign in / sign out (returns CSRF token) |
| `GET` | `/auth/me` | Current session |
| `PATCH` | `/auth/profile` · `POST /auth/password` | Profile update and password change |

### Tickets
| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/tickets` | Paginated list with filters & sorting |
| `POST` | `/tickets` | Create ticket (SLA frozen on creation) |
| `GET` | `/tickets/{id}` | Ticket detail with thread, events, equipment, and attachments |
| `PATCH` | `/tickets/{id}` | Status, priority, category, agent, client/equipment, tags |
| `POST` | `/tickets/{id}/comments` | Public reply or internal note |
| `POST` | `/tickets/{id}/attachments` | Upload up to 5 files (max 10 MB each) |
| `GET` | `/attachments/{id}` | Authenticated download with sanitized MIME |
| `POST` | `/tickets/bulk` | Bulk action (`assign_me`, `status`, `priority`, …) |
| `GET` | `/tickets/export.csv` | CSV export (admin) |

Filters for `/tickets`: `q`, `status`, `priority`, `category_id`, `client_id`, `assignee`, `tag`, `sla`, `view` (`mine`, `unassigned`, `overdue`), `sort`, `page`, `per_page`.

### External contact-form intake
| Method | Route | Auth |
| --- | --- | --- |
| `POST` | `/intake/contact` | Shared header `X-Intake-Key` (server-to-server; CSRF-exempt) |

Used by `https://makotech.ch/api/contact.php` to create a real ticket (client record by email, non-login requester, `web` source, tag `makotech.ch`, staff notification, and visitor confirmation email). Disabled with `503` until `TF_INTAKE_API_KEY` is set.

### Clients & equipment
| Method | Route | Role |
| --- | --- | --- |
| `GET/POST` | `/clients` · `GET/PATCH/DELETE /clients/{id}` | staff |
| `GET` | `/clients/me` | requester |
| `GET` | `/equipment` · `/equipment/{id}` · `/equipment/lookup` | authenticated (scoped) |
| `POST/PATCH/DELETE` | `/equipment` · `/equipment/{id}` | staff |

### Dashboard, admin & platform
| Method | Route | Role |
| --- | --- | --- |
| `GET` | `/dashboard` | staff |
| `GET` | `/meta` | authenticated |
| `GET` | `/notifications` · `POST /notifications/read` | authenticated |
| `GET/POST` | `/users` · `PATCH/DELETE /users/{id}` | admin |
| `GET/POST` | `/categories` · `PATCH/DELETE /categories/{id}` | read: authenticated · write: admin |
| `GET` | `/sla-policies` · `PUT /sla-policies/{priority}` | admin |
| `GET/PUT` | `/settings` | admin |
| `GET` | `/admin/outbox` · `/admin/activity` | admin |
| `GET/POST/PATCH/DELETE` | `/platform/companies` | superadmin |
| `GET` | `/health` | public |

---

## Production deployment

Includes an idempotent Ubuntu 24.04 installer tailored for **Oracle Cloud Always Free** (or any VPS):

```bash
sudo bash deploy/install.sh
```

Sets up the system user, Python virtualenv, hardened `systemd` unit, **Caddy** with automatic HTTPS + HSTS + `20mb` body limit, firewall, initial admin, daily backups verified with `PRAGMA integrity_check` (`deploy/backup.sh`), and WAL-safe restore (`deploy/restore.sh`).

Step-by-step guide: **[deploy/README.md](deploy/README.md)**.

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `TF_HOST` / `TF_PORT` | `127.0.0.1` / `8000` | Server bind address (`run.sh`) |
| `TF_DATA_DIR` | `./data` | Data directory |
| `TF_DB` | `$TF_DATA_DIR/tickets.db` | SQLite database path |
| `TF_UPLOAD_DIR` | `$TF_DATA_DIR/uploads` | Attachments directory |
| `TF_PUBLIC_URL` | `http://127.0.0.1:8000` | Public base URL for email links |
| `TF_SUPPORT_EMAIL` | `service@makotech.ch` | Support email (`Reply-To` and defaults) |
| `TF_SMTP_HOST` / `PORT` / `TLS` / `USER` / `PASSWORD` / `FROM` | *(empty)* | Real SMTP configuration (SSL/STARTTLS) |
| `TF_SEED` | `0` | `1` to seed demo data on empty DB (`run.sh` enables it) |
| `TF_DEMO` | `0` | `1` to show demo accounts on sign-in (`run.sh` enables it) |
| `TF_COOKIE_SECURE` | `0` | `1` to require HTTPS for session cookies |
| `TF_SESSION_DAYS` | `7` | Session lifetime in days |
| `TF_INTAKE_API_KEY` | *(empty → disabled)* | Shared secret (`X-Intake-Key`) for `POST /api/intake/contact` |
| `TF_INTAKE_COMPANY_ID` | `0` | Target company ID for intake tickets (`0` → first active company) |
| `TF_INTAKE_COMPANY_SLUG` | *(empty)* | Target company slug when `TF_INTAKE_COMPANY_ID` is not set |
| `TF_INTAKE_ACTOR_EMAIL` | `web-intake@makotech.invalid` | Non-login system requester used for intake tickets |
| `TF_INTAKE_ACTOR_NAME` | `Formulario web · makotech.ch` | Display name for the intake requester |
| `TF_DEBUG` | `0` | `1` to expose `/docs`, `/redoc`, and `/openapi.json` |
| `TF_LOG_LEVEL` | `INFO` | Application log level |

For a clean local install: `TF_SEED=0 TF_DEMO=0 ./run.sh`, then create the first admin via `deploy/create_admin.py` or `/api/auth/register`.

---

## Design decisions

- **SQLite without ORM**: explicit schema, readable SQL queries, single-file deployment. `PRAGMA journal_mode=WAL`, `busy_timeout=15000`, and enforced foreign keys.
- **Frozen SLA per ticket**: editing an SLA policy never rewrites history; each ticket keeps the targets it was born with.
- **404 for foreign resources**: prevents leaking existence of tickets, clients, or equipment across tenants or users.
- **Zero frontend build**: native ES modules, CSS custom properties, and zero external runtime dependencies.
- **Real SMTP delivery**: when `TF_SMTP_HOST` is set, emails are delivered in the background via SSL/STARTTLS with retries; the outbox always keeps an audit copy.
- **Deterministic demo**: seed 42 for reproducible metrics and tests.

## Technical notes

- **Email**: works out of the box — set `TF_SMTP_*` to deliver over the Internet. Without SMTP configured, every email is still recorded in `email_outbox` so nothing is lost.
- Attachments are stored on local disk alongside data, with size limits (10 MB, max 5 per upload) and an extension/MIME allowlist.
- Notifications refresh via 60-second polling.

---

Built with FastAPI, SQLite, and hand-crafted JavaScript. Zero frontend dependencies.

## Author

[https://makotech.ch](https://makotech.ch)
