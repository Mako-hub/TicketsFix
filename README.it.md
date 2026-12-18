# TicketsFix

🌐 [English](README.md) · [Español](README.es.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · **Italiano**

**Sistema di ticketing di supporto IT multi-azienda — verificato e pronto per la produzione.**
FastAPI + SQLite (WAL) + SPA vanilla ES-modules senza dipendenze frontend, senza ORM e senza fase di build. Parte dell'ecosistema **[makotech.ch](https://makotech.ch)**.

> *"Supporto che non si perde mai tra le email."*

---

## Schermate

| Dashboard | Ticket |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard-v6.png) | ![Ticket](docs/screenshots/ticket-v5.png) |

| Ticket | Accesso |
| --- | --- |
| ![Lista ticket](docs/screenshots/tickets-v6.png) | ![Accesso](docs/screenshots/login-v2.png) |

| Impostazioni (Modalità chiara) | Clienti e Hardware |
| --- | --- |
| ![Impostazioni](docs/screenshots/settings-light-v4.png) | ![Clienti e Hardware](docs/screenshots/clients-v4.png) |

| Inventario | Nuovo ticket |
| --- | --- |
| ![Inventario](docs/screenshots/equipment-v1.png) | ![Nuovo ticket](docs/screenshots/composer-v1.png) |

---

## Funzionalità incluse

### Prodotto
- **Clienti e parco hardware**: pensato per tecnici IT indipendenti e piccoli team. Ogni cliente raccoglie i propri dispositivi (monitor, stampanti, scanner, portatili, ecc.) e all'apertura del ticket si collegano cliente e dispositivo inline.
- **Integrazione nativa con ProntoFix**: ogni dispositivo può memorizzare il proprio ID **ProntoFix** a 9 cifre (`123 456 789`) per avviare l'assistenza remota in 1 clic (`prontofix://connect/<ID>?ticket=<REF>`) dal ticket e dalla scheda cliente.
- **Scanner codici a barre ed etichette QR**: scansione con fotocamera o lettore USB/Bluetooth, etichette QR stampabili collegate direttamente al dispositivo e ricerca catalogo.
- **Multi-azienda (multi-tenant)**: isolamento rigoroso per `company_id`, console piattaforma `/api/platform/*` per superadmin e link opzionale di registrazione clienti per azienda (`/#/join/<slug>`).
- **5 lingue**: Italiano, English, Español, Deutsch e Français con rilevamento automatico del browser (`Auto`) e parità verificata dai test.
- **Ciclo di vita completo**: `open → in_progress → waiting → resolved → closed`, con riapertura controllata e validazione delle transizioni.
- **Priorità e categorie**: `low`, `normal`, `high`, `urgent` e categorie personalizzabili con colore e ordine.
- **SLA reali**: obiettivi di prima risposta e risoluzione congelati alla creazione del ticket e calcolati in tempo reale (`on_track`, `at_risk`, `breached`, `met`).
- **Assegnazione e code**: viste "I miei ticket", "Non assegnati" e "Scaduti", più assegnazione automatica opzionale all'agente meno carico.
- **Conversazione**: risposte pubbliche e note interne (nascoste ai clienti).
- **Allegati**: fino a 10 MB per file (max 5 per invio), whitelist estensioni/MIME e download autenticato.
- **Azioni massive ed esportazione CSV**: aggiornamento multiplo ed esportazione CSV protetta contro formula injection.
- **Ricerca globale e filtri condivisibili**: filtri combinabili nell'URL (testo, stato, priorità, categoria, cliente, agente).
- **Dashboard metriche**: KPI, volume 14 giorni, distribuzione stati, carico del team, rispetto SLA e ticket critici.
- **Notifiche ed email SMTP reali**: inbox in-app + invio SMTP HTML/testo (SSL/STARTTLS con `BackgroundTasks`), retry automatici, recupero code all'avvio e audit `email_outbox` (`queued` / `sent` / `failed`).
- **Audit trail**: ogni modifica registra autore, campo, valore precedente e nuovo.
- **Ruoli**: `admin`, `agent`, `requester` e `superadmin`. Gli ID estranei restituiscono `404` (senza rivelarne l'esistenza); solo lo staff può creare, modificare o eliminare dispositivi.

### Interfaccia
- SPA con routing hash, senza build né framework JS.
- **Tre temi dell'interfaccia** — console fosforo ambra predefinita (ossidiana `#07090e` + ambra `#f59e0b`), variante fosforo verde e modalità carta chiara, salvati nel browser — con font **Inter** e **JetBrains Mono** self-hosted.
- Layout responsive verificato su desktop (`1366px+`) e mobile (`390px`) senza overflow orizzontale.
- Accessibilità WCAG AA: contrasto verificato, landmark, schede ARIA (`role="tablist"`), focus visibile, skip link funzionante, righe navigabili da tastiera, focus trap nei modali e conservazione del focus durante la ricerca.

### Sicurezza e operatività
- Password **PBKDF2-SHA256** (260.000 iterazioni, salt per utente, confronto a tempo costante e protezione timing sul login).
- Sessioni opache su database (token hash SHA-256), cookie `HttpOnly`, `SameSite=Lax` e `Secure` in produzione.
- **CSRF** double-submit (`X-CSRF-Token` + token di sessione) su ogni scrittura + controllo rigoroso `Origin`.
- Protezione brute-force (8 tentativi / 10 min per IP + email) e limite dedicato invii email per IP (30 / 10 min su `register`, `join`, `resend`, `forgot`).
- Header `HSTS`, `CSP` rigorosa senza CDN esterni (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` e `Permissions-Policy`.
- Swagger (`/docs`, `/openapi.json`) e account demo **disattivati di default**.
- SQL sempre parametrizzato; HTML escapato di default (`ui.html` e `html.escape`); MIME sanificato sui download.
- Logging strutturato + exception handler globale `500` senza esporre stack trace.
- **CI GitHub Actions** (`.github/workflows/ci.yml`): `ruff` + `bandit` + `pytest` ad ogni push e PR.

---

## Avvio rapido

```bash
./run.sh
```

Apri <http://127.0.0.1:8000>. Al primo avvio crea il virtualenv, installa le dipendenze, inizializza SQLite e carica la demo locale (`TF_SEED=1 TF_DEMO=1`).

### Account demo

| Ruolo | Email | Password |
| --- | --- | --- |
| Amministratore | `admin@ticketsfix.app` | `Admin123!` |
| Agente | `sofia@ticketsfix.app` | `Agent123!` |
| Agente | `diego@ticketsfix.app` | `Agent123!` |
| Cliente | `cliente@ticketsfix.app` | `Client123!` |
| Cliente | `luis@nimbus.io` | `Demo123!` |
| Cliente | `elena@vertex.dev` | `Demo123!` |
| Cliente | `marcos@lumen.co` | `Demo123!` |

### Avvio manuale

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
TF_SEED=1 TF_DEMO=1 .venv/bin/uvicorn app.main:app --reload
```

---

## Test e qualità

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check app tests
.venv/bin/bandit -q -r app -lll
.venv/bin/python -m pytest -v
```

```
49 passed, 1 skipped
```

---

## Deploy e configurazione

Installer idempotente Ubuntu 24.04 pensato per **Oracle Cloud Always Free** o qualsiasi VPS:

```bash
sudo bash deploy/install.sh
```

Configura utente di sistema, virtualenv, servizio `systemd` blindato, **Caddy** con HTTPS automatico + HSTS + limite body `20mb`, firewall, primo amministratore, backup giornalieri verificati (`deploy/backup.sh` con `PRAGMA integrity_check`) e ripristino sicuro per WAL (`deploy/restore.sh`). Guida completa: **[deploy/README.md](deploy/README.md)**.

| Variabile | Predefinito | Descrizione |
| --- | --- | --- |
| `TF_HOST` / `TF_PORT` | `127.0.0.1` / `8000` | Indirizzo del server (`run.sh`) |
| `TF_DATA_DIR` | `./data` | Cartella dati |
| `TF_DB` | `$TF_DATA_DIR/tickets.db` | Percorso database SQLite |
| `TF_UPLOAD_DIR` | `$TF_DATA_DIR/uploads` | Allegati |
| `TF_PUBLIC_URL` | `http://127.0.0.1:8000` | URL pubblico per i link email |
| `TF_SUPPORT_EMAIL` | `service@makotech.ch` | Email di supporto (`Reply-To` e default) |
| `TF_SMTP_HOST` / `PORT` / `TLS` / `USER` / `PASSWORD` / `FROM` | *(vuoto)* | Configurazione SMTP reale (SSL/STARTTLS) |
| `TF_SEED` / `TF_DEMO` | `0` | `1` per caricare la demo (`run.sh` li abilita) |
| `TF_COOKIE_SECURE` | `0` | `1` per richiedere HTTPS sui cookie |
| `TF_SESSION_DAYS` | `7` | Durata sessione (giorni) |
| `TF_DEBUG` | `0` | `1` per esporre `/docs`, `/redoc` e `/openapi.json` |
| `TF_LOG_LEVEL` | `INFO` | Livello di log |

---

## Autore

[https://makotech.ch](https://makotech.ch)
