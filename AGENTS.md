# TicketsFix — Project Guide for AI Agents

TicketsFix (`https://ticketsfix.makotech.ch`) is a **multi-tenant responsive web application** (no native mobile app, no frontend build step) built and operated under the **`makotech.ch`** brand.

## Non-Negotiable Principles
1. **Stack & zero-bloat**: Python 3.12+ + FastAPI + stdlib SQLite (WAL) + vanilla ES-module JS/CSS SPA. Do **not** introduce React, Vue, Tailwind, Node build pipelines, or external databases unless explicitly asked.
2. **Web-first & responsive**: Every screen must work cleanly on both desktop (`1366px+`) and mobile (`390px`) with zero horizontal overflow.
3. **Strict multi-tenant isolation (`company_id`)**:
   - Every tenant-scoped query/mutation (`tickets`, `users`, `categories`, `sla_policies`, `settings`, `email_outbox`, `attachments`, `ticket_events`, `dashboard`, `meta`) **must** filter by `company_id`.
   - Cross-tenant resource IDs must return `404` (never leak existence).
   - Superadmin (`users.is_superadmin = 1`) manages companies only via `/api/platform/*`.
   - All SQLite schema changes must be idempotent in `app/db.py:_migrate()` and keep `PRAGMA foreign_key_check` clean.
4. **5 languages (`ES`, `EN`, `FR`, `IT`, `DE`) — auto-detected from system**:
   - Never hardcode visible UI strings directly in views. Always add keys to **all 5** files in `static/js/locales/{es,en,fr,it,de}.js` and reference them with `t("key")`.
   - Keep `app/i18n.py` in sync for all 5 languages for emails, verification pages, defaults, and auth messages.
   - Preserve automatic OS/browser language detection (`Auto`) via `static/js/i18n.js`.
5. **Brand**: Keep the name **TicketsFix** (never `ticketfix`) and preserve the subtle **`makotech.ch`** attribution on auth screens, sidebar footer, verification page, and emails.
6. **Security & secrets**: Never commit `.env`, SQLite `.db` files, SSH keys, or passwords. Production secrets live only in `/etc/ticketsfix.env` on the server.

## Key Paths
- `schema.sql`, `app/db.py` — SQLite schema and idempotent migrations.
- `app/deps.py`, `app/security.py`, `app/models.py` — auth, CSRF, session/tenant guards, Pydantic schemas.
- `app/routers/{auth,tickets,dashboard,admin,platform}.py` — API endpoints.
- `app/services/{tickets,stats,tenants,mailer,activity,serializers}.py` — domain logic & SMTP mailer.
- `app/i18n.py` — backend localization (`es`, `en`, `fr`, `it`, `de`).
- `static/js/{app,api,ui,store,i18n}.js`, `static/js/locales/*.js`, `static/js/views/*.js` — frontend SPA.
- `deploy/` — Ubuntu 24.04 + Caddy + systemd + daily backup installer scripts.

## Verification (required before any deploy)
```bash
.venv/bin/python -m pytest -v
```
Every PR/change must keep all tests passing — including `tests/test_api.py`, `tests/test_multitenant.py` (cross-tenant isolation + legacy migration), and `tests/test_i18n.py` (exact key & placeholder parity across all 5 languages).

## Production Deploy
- Target: Oracle Always Free VM (`/opt/ticketsfix`, systemd service `ticketsfix`, Caddy HTTPS, data in `/var/lib/ticketsfix`, daily backups in `/var/backups/ticketsfix`).
- Sync with `rsync` (excluding `.venv`, `data`, `__pycache__`, `.pytest_cache`, `.git`), `chown -R ticketsfix:ticketsfix /opt/ticketsfix`, `systemctl restart ticketsfix`, and verify `https://ticketsfix.makotech.ch/api/health`.
