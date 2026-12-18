# TicketsFix

🌐 [English](README.md) · [Español](README.es.md) · **Deutsch** · [Français](README.fr.md) · [Italiano](README.it.md)

**Mandantenfähiges IT-Support-Ticketsystem — geprüft und produktionsbereit.**
FastAPI + SQLite (WAL) + Vanilla-ES-Module-SPA ohne externe Frontend-Abhängigkeiten, ohne ORM und ohne Build-Schritt. Teil des **[makotech.ch](https://makotech.ch)**-Ökosystems.

> *"Support, der nicht zwischen E-Mails verloren geht."*

---

## Screenshots

| Dashboard | Ticket |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard-v6.png) | ![Ticket](docs/screenshots/ticket-v5.png) |

| Tickets | Anmeldung |
| --- | --- |
| ![Tickets](docs/screenshots/tickets-v6.png) | ![Anmeldung](docs/screenshots/login-v2.png) |

| Einstellungen (Hellmodus) | Kunden & Hardware |
| --- | --- |
| ![Einstellungen](docs/screenshots/settings-light-v4.png) | ![Kunden & Hardware](docs/screenshots/clients-v4.png) |

| Geräteverwaltung | Neues Ticket |
| --- | --- |
| ![Geräteverwaltung](docs/screenshots/equipment-v1.png) | ![Neues Ticket](docs/screenshots/composer-v1.png) |

---

## Funktionsumfang

### Produkt
- **Kunden & Kundengeräte**: zugeschnitten auf IT-Techniker (Einzelunternehmen oder Teams). Jeder Kunde bündelt seine eigene Hardware (Monitore, Drucker, Scanner, Laptops usw.); beim Erstellen eines Tickets werden Kunde und Gerät direkt inline verknüpft.
- **Native ProntoFix-Integration**: jedes Gerät speichert seine 9-stellige **ProntoFix**-ID (`123 456 789`) für Fernwartung mit 1 Klick (`prontofix://connect/<ID>?ticket=<REF>`) direkt aus dem Ticket und der Kundenkarte.
- **Barcode-Scanner & QR-Etiketten**: Scannen per Smartphone-/Laptop-Kamera oder USB-/Bluetooth-Handscanner, druckbare QR-Etiketten direkt zum Gerät und intelligente Produktsuche.
- **Mandantenfähigkeit (Multi-Tenant)**: strikte Trennung über `company_id`, Superadmin-Konsole `/api/platform/*` und optionaler Kunden-Registrierungslink pro Unternehmen (`/#/join/<slug>`).
- **5 Sprachen**: Deutsch, English, Español, Français und Italiano mit automatischer Browser-Erkennung (`Auto`) und testgesicherter Schlüssel- und Platzhalter-Parität.
- **Vollständiger Ticket-Lebenszyklus**: `open → in_progress → waiting → resolved → closed` mit kontrollierter Wiedereröffnung und Status-Übergangsvalidierung.
- **Prioritäten & Kategorien**: `low`, `normal`, `high`, `urgent` sowie frei konfigurierbare Kategorien mit Farbe und Reihenfolge.
- **Echte SLAs**: Erstantwort- und Lösungsziele pro Priorität, bei Ticketerstellung eingefroren und live ausgewertet (`on_track`, `at_risk`, `breached`, `met`).
- **Zuweisung & Ansichten**: „Meine Tickets“, „Nicht zugewiesen“ und „Überfällig“ sowie optionale automatische Zuweisung an den am wenigsten ausgelasteten Techniker.
- **Verlauf**: öffentliche Antworten und interne Notizen (für Kunden unsichtbar).
- **Anhänge**: bis 10 MB pro Datei (max. 5 pro Upload), Dateiendungs-/MIME-Whitelist und authentifizierter Download.
- **Massenaktionen & CSV-Export**: mehrere Tickets gleichzeitig zuweisen oder aktualisieren sowie formelinjektionssicherer CSV-Export.
- **Globale Suche & teilbare Filter**: kombinierbare Filter in der URL (Text, Status, Priorität, Kategorie, Kunde, Agent).
- **Kennzahlen-Dashboard**: KPIs, 14-Tage-Volumen, Statusverteilung, Teamauslastung, SLA-Erfüllung und kritische Tickets.
- **Benachrichtigungen & echter SMTP-Versand**: In-App-Postfach + asynchroner HTML-/Text-SMTP-Versand (SSL/STARTTLS über `BackgroundTasks`) mit automatischen Wiederholungen, Nachholung hängender Mails beim Start und vollständigem `email_outbox`-Audit (`queued` / `sent` / `failed`).
- **Audit-Protokoll**: jede Änderung speichert Akteur, Feld, alten und neuen Wert.
- **Rollen**: `admin`, `agent`, `requester` und `superadmin`. Fremde oder unberechtigte IDs liefern `404` (kein Informationsleck); nur Staff kann Geräte erstellen, bearbeiten oder löschen.

### Oberfläche
- Hash-geroutete SPA ohne Build-Schritt und ohne JS-Frameworks.
- **Drei Oberflächenthemen** — standardmäßig Bernstein-Phosphor-Konsole (Obsidian `#07090e` + Bernstein `#f59e0b`), grüne Phosphor-Variante und heller Papiermodus, im Browser gespeichert — mit selbst gehosteten Schriftarten **Inter** & **JetBrains Mono**.
- Responsives Design für Desktop (`1366px+`) und Mobilgeräte (`390px`) ohne horizontales Überlaufen.
- WCAG-AA-Barrierefreiheit: geprüfte Kontraste, Landmarks, ARIA-Tabs (`role="tablist"`), sichtbarer Fokus, funktionierender Skip-Link, per Tastatur bedienbare Ticketzeilen, Focus-Trap in Dialogen und erhaltener Fokus beim Filtern.
- Skeleton-Loader, Leerzustände, Inline-Fehler, Toasts und `prefers-reduced-motion`.

### Sicherheit & Betrieb
- **PBKDF2-SHA256**-Passwörter (260.000 Iterationen, eigener Salt, zeitkonstanter Vergleich, Timing-Schutz beim Login).
- Opake Datenbank-Sessions (SHA-256-gehashte Tokens), `HttpOnly`, `SameSite=Lax` und `Secure`-Cookie in Produktion.
- Double-Submit-**CSRF** (`X-CSRF-Token` + Session-Token) auf allen Schreib-Endpunkten plus strikte `Origin`-Prüfung.
- Brute-Force-Schutz (8 Versuche / 10 Min. pro IP + E-Mail) sowie eigenes E-Mail-Versandlimit (30 / 10 Min. pro IP auf `register`, `join`, `resend`, `forgot`).
- `HSTS`, strikte `CSP` ohne externe CDNs (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` und `Permissions-Policy`.
- Swagger (`/docs`, `/openapi.json`) und Demo-Konten standardmäßig **deaktiviert**.
- Durchgehend parametrisiertes SQL; automatisches HTML-Escaping auf Client (`ui.html`) und Server (`html.escape`); MIME-Whitelist beim Download.
- Strukturiertes Logging + globaler `500`-Exception-Handler ohne Stack-Trace-Ausgabe.
- **GitHub Actions CI** (`.github/workflows/ci.yml`): `ruff` + `bandit` + `pytest` bei jedem Push und PR.

---

## Schnellstart

```bash
./run.sh
```

Öffne <http://127.0.0.1:8000>. Der erste Start richtet das Virtualenv ein, installiert Abhängigkeiten, initialisiert SQLite und lädt die lokale Demo (`TF_SEED=1 TF_DEMO=1`).

### Demo-Konten

| Rolle | E-Mail | Passwort |
| --- | --- | --- |
| Administrator | `admin@ticketsfix.app` | `Admin123!` |
| Agent | `sofia@ticketsfix.app` | `Agent123!` |
| Agent | `diego@ticketsfix.app` | `Agent123!` |
| Kunde | `cliente@ticketsfix.app` | `Client123!` |
| Kunde | `luis@nimbus.io` | `Demo123!` |
| Kunde | `elena@vertex.dev` | `Demo123!` |
| Kunde | `marcos@lumen.co` | `Demo123!` |

### Manueller Start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
TF_SEED=1 TF_DEMO=1 .venv/bin/uvicorn app.main:app --reload
```

---

## Tests & Qualität

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check app tests
.venv/bin/bandit -q -r app -lll
.venv/bin/python -m pytest -v
```

Die Testsuite läuft auf einer isolierten temporären Datenbank und prüft: Login & Sessions, CSRF & `Origin`, Rate-Limiting (`429`), Mandantentrennung & Legacy-Migration, 5-Sprachen-i18n-Parität, Ticket-Lebenszyklus & Audit, interne Notizen, Anhänge (Upload, `413`/Max-5, Download & MIME-Sanitizing), Kunden/Geräte/QR/ProntoFix, überschrittene SLAs (`overdue`), E-Mail-Verifizierung & Passwort-Reset, SMTP/Outbox (`failed`) sowie WAL-Backup & Restore.

```
49 passed, 1 skipped
```

---

## Produktion & Konfiguration

Idempotentes Ubuntu-24.04-Installationsskript für **Oracle Cloud Always Free** oder jeden VPS:

```bash
sudo bash deploy/install.sh
```

Richtet Systembenutzer, Virtualenv, gehärteten `systemd`-Dienst, **Caddy** mit automatischem HTTPS + HSTS + `20mb`-Limit, Firewall, ersten Admin, tägliche geprüfte Backups (`deploy/backup.sh` mit `PRAGMA integrity_check`) und WAL-sicheres Restore (`deploy/restore.sh`) ein. Ausführliche Anleitung: **[deploy/README.md](deploy/README.md)**.

| Variable | Standard | Beschreibung |
| --- | --- | --- |
| `TF_HOST` / `TF_PORT` | `127.0.0.1` / `8000` | Server-Adresse (`run.sh`) |
| `TF_DATA_DIR` | `./data` | Datenverzeichnis |
| `TF_DB` | `$TF_DATA_DIR/tickets.db` | Pfad zur SQLite-Datenbank |
| `TF_UPLOAD_DIR` | `$TF_DATA_DIR/uploads` | Anhänge |
| `TF_PUBLIC_URL` | `http://127.0.0.1:8000` | Öffentliche URL für E-Mail-Links |
| `TF_SUPPORT_EMAIL` | `service@makotech.ch` | Support-E-Mail (`Reply-To` & Defaults) |
| `TF_SMTP_HOST` / `PORT` / `TLS` / `USER` / `PASSWORD` / `FROM` | *(leer)* | SMTP-Zugangsdaten (SSL/STARTTLS) |
| `TF_SEED` / `TF_DEMO` | `0` | `1` für Demo-Daten / Demo-Konten (`run.sh` aktiviert sie) |
| `TF_COOKIE_SECURE` | `0` | `1` für HTTPS-Pflicht bei Session-Cookies |
| `TF_SESSION_DAYS` | `7` | Sitzungsdauer in Tagen |
| `TF_DEBUG` | `0` | `1` aktiviert `/docs`, `/redoc` und `/openapi.json` |
| `TF_LOG_LEVEL` | `INFO` | Log-Level |

---

## Autor

[https://makotech.ch](https://makotech.ch)
