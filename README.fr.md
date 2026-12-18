# TicketsFix

🌐 [English](README.md) · [Español](README.es.md) · [Deutsch](README.de.md) · **Français** · [Italiano](README.it.md)

**Système de billetterie IT multi-entreprise — vérifié et prêt pour la production.**
FastAPI + SQLite (WAL) + SPA vanilla en modules ES sans dépendances frontend, sans ORM et sans étape de build. Fait partie de l'écosystème **[makotech.ch](https://makotech.ch)**.

> *"Un support qui ne se perd jamais entre les e-mails."*

---

## Captures d'écran

| Tableau de bord | Ticket |
| --- | --- |
| ![Tableau de bord](docs/screenshots/dashboard-v6.png) | ![Ticket](docs/screenshots/ticket-v5.png) |

| Tickets | Connexion |
| --- | --- |
| ![Tickets](docs/screenshots/tickets-v6.png) | ![Connexion](docs/screenshots/login-v2.png) |

| Paramètres (Mode clair) | Clients & Matériel |
| --- | --- |
| ![Paramètres](docs/screenshots/settings-light-v4.png) | ![Clients & Matériel](docs/screenshots/clients-v4.png) |

| Parc matériel | Nouveau ticket |
| --- | --- |
| ![Parc matériel](docs/screenshots/equipment-v1.png) | ![Nouveau ticket](docs/screenshots/composer-v1.png) |

---

## Ce qui est inclus

### Produit
- **Clients et parc matériel**: conçu pour les techniciens indépendants et les équipes IT. Chaque client regroupe son propre matériel (écrans, imprimantes, scanners, ordinateurs portables, etc.) et la création d'un ticket lie client et équipement en ligne.
- **Intégration native ProntoFix**: chaque appareil peut enregistrer son identifiant **ProntoFix** à 9 chiffres (`123 456 789`) pour lancer une prise en main à distance en 1 clic (`prontofix://connect/<ID>?ticket=<REF>`) depuis le ticket et la fiche client.
- **Lecteur code-barres & étiquettes QR**: scan via caméra mobile/ordinateur ou douchette USB/Bluetooth, étiquettes QR imprimables vers la fiche équipement et recherche intelligente.
- **Multi-entreprise (multi-tenant)**: isolation stricte par `company_id`, console plateforme `/api/platform/*` pour le superadministrateur et lien optionnel d'inscription client par entreprise (`/#/join/<slug>`).
- **5 langues**: Français, English, Español, Deutsch et Italiano avec détection automatique du navigateur (`Auto`) et parité vérifiée par tests.
- **Cycle de vie complet**: `open → in_progress → waiting → resolved → closed`, avec réouverture contrôlée et validation des transitions.
- **Priorités & catégories**: `low`, `normal`, `high`, `urgent` et catégories personnalisables (couleur et ordre).
- **SLA réels**: objectifs de première réponse et de résolution figés à la création du ticket et évalués en temps réel (`on_track`, `at_risk`, `breached`, `met`).
- **Affectation & vues**: « Mes tickets », « Non assignés » et « En retard », plus affectation automatique optionnelle à l'agent le moins chargé.
- **Fil de discussion**: réponses publiques et notes internes (invisibles pour les clients).
- **Pièces jointes**: jusqu'à 10 Mo par fichier (max. 5 par envoi), liste blanche d'extensions/MIME et téléchargement authentifié.
- **Actions groupées & export CSV**: mise à jour par lots et export CSV protégé contre l'injection de formules.
- **Recherche globale & filtres partageables**: filtres combinables dans l'URL (texte, statut, priorité, catégorie, client, agent).
- **Tableau de bord**: KPIs, volume sur 14 jours, répartition par statut, charge de l'équipe, respect des SLA et tickets critiques.
- **Notifications & e-mails SMTP réels**: boîte in-app + envoi SMTP HTML/texte (SSL/STARTTLS via `BackgroundTasks`) avec tentatives automatiques, reprise au démarrage et journal `email_outbox` (`queued` / `sent` / `failed`).
- **Journal d'audit**: chaque modification trace acteur, champ, ancienne et nouvelle valeur.
- **Rôles**: `admin`, `agent`, `requester` et `superadmin`. Les ressources étrangères renvoient `404` (sans révéler leur existence) ; seul le staff peut créer, modifier ou supprimer du matériel.

### Interface
- SPA à routage par hash, sans étape de build ni framework JS.
- **Trois thèmes d'interface** — console phosphore ambre par défaut (obsidienne `#07090e` + ambre `#f59e0b`), variante phosphore vert et mode papier clair, persistés dans le navigateur — avec polices **Inter** et **JetBrains Mono** auto-hébergées.
- Design responsive vérifié sur bureau (`1366px+`) et mobile (`390px`) sans débordement horizontal.
- Accessibilité WCAG AA: contrastes vérifiés, repères ARIA (`role="tablist"`), focus visible, lien d'évitement fonctionnel, lignes navigables au clavier, piège de focus dans les modales et conservation du focus lors du filtrage.

### Sécurité & exploitation
- Mots de passe **PBKDF2-SHA256** (260 000 itérations, sel unique, comparaison à temps constant et protection contre l'énumération par timing).
- Sessions opaques en base (jetons hachés en SHA-256), cookie `HttpOnly`, `SameSite=Lax` et `Secure` en production.
- **CSRF** par double soumission (`X-CSRF-Token` + jeton de session) sur toute écriture + vérification stricte de `Origin`.
- Protection brute-force (8 tentatives / 10 min par IP + e-mail) et quota d'envoi d'e-mails par IP (30 / 10 min sur `register`, `join`, `resend`, `forgot`).
- En-têtes `HSTS`, `CSP` stricte sans CDN externe (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` et `Permissions-Policy`.
- Swagger (`/docs`, `/openapi.json`) et comptes démo **désactivés par défaut**.
- SQL paramétré partout, échappement HTML par défaut (`ui.html` et `html.escape`), MIME assaini au téléchargement.
- Journaux structurés + gestionnaire global `500` sans fuite de trace.
- **CI GitHub Actions** (`.github/workflows/ci.yml`): `ruff` + `bandit` + `pytest` sur chaque push et PR.

---

## Démarrage rapide

```bash
./run.sh
```

Ouvrez <http://127.0.0.1:8000>. Le premier lancement crée l'environnement virtuel, installe les dépendances, initialise SQLite et charge la démo locale (`TF_SEED=1 TF_DEMO=1`).

### Comptes de démonstration

| Rôle | E-mail | Mot de passe |
| --- | --- | --- |
| Administrateur | `admin@ticketsfix.app` | `Admin123!` |
| Agent | `sofia@ticketsfix.app` | `Agent123!` |
| Agent | `diego@ticketsfix.app` | `Agent123!` |
| Client | `cliente@ticketsfix.app` | `Client123!` |
| Client | `luis@nimbus.io` | `Demo123!` |
| Client | `elena@vertex.dev` | `Demo123!` |
| Client | `marcos@lumen.co` | `Demo123!` |

### Lancement manuel

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
TF_SEED=1 TF_DEMO=1 .venv/bin/uvicorn app.main:app --reload
```

---

## Tests & qualité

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

## Déploiement & configuration

Installateur idempotent Ubuntu 24.04 pour **Oracle Cloud Always Free** ou tout VPS :

```bash
sudo bash deploy/install.sh
```

Configure l'utilisateur système, le virtualenv, le service `systemd` durci, **Caddy** avec HTTPS automatique + HSTS + limite de corps `20mb`, le pare-feu, le premier administrateur, les sauvegardes quotidiennes vérifiées (`deploy/backup.sh` via `PRAGMA integrity_check`) et la restauration compatible WAL (`deploy/restore.sh`). Guide complet : **[deploy/README.md](deploy/README.md)**.

| Variable | Par défaut | Description |
| --- | --- | --- |
| `TF_HOST` / `TF_PORT` | `127.0.0.1` / `8000` | Adresse d'écoute (`run.sh`) |
| `TF_DATA_DIR` | `./data` | Répertoire de données |
| `TF_DB` | `$TF_DATA_DIR/tickets.db` | Chemin de la base SQLite |
| `TF_UPLOAD_DIR` | `$TF_DATA_DIR/uploads` | Pièces jointes |
| `TF_PUBLIC_URL` | `http://127.0.0.1:8000` | URL publique pour les liens e-mail |
| `TF_SUPPORT_EMAIL` | `service@makotech.ch` | E-mail de support (`Reply-To` et défauts) |
| `TF_SMTP_HOST` / `PORT` / `TLS` / `USER` / `PASSWORD` / `FROM` | *(vide)* | Paramètres SMTP réels (SSL/STARTTLS) |
| `TF_SEED` / `TF_DEMO` | `0` | `1` pour la démo locale (`run.sh` les active) |
| `TF_COOKIE_SECURE` | `0` | `1` pour exiger HTTPS sur le cookie |
| `TF_SESSION_DAYS` | `7` | Durée de session (jours) |
| `TF_DEBUG` | `0` | `1` pour activer `/docs`, `/redoc` et `/openapi.json` |
| `TF_LOG_LEVEL` | `INFO` | Niveau de logs |

---

## Auteur

[https://makotech.ch](https://makotech.ch)
