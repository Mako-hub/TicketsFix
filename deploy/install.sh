#!/usr/bin/env bash
# Instalador de TicketsFix para Ubuntu 24.04 (Oracle Cloud Always Free o cualquier VPS).
#
# Uso normal, desde el proyecto ya subido al servidor:
#     sudo bash deploy/install.sh
#
# También admite modo no interactivo:
#     sudo DOMAIN=ticketsfix.makotech.ch LE_EMAIL=tu@correo.com \
#          ADMIN_EMAIL=admin@makotech.ch ADMIN_NAME=Ana \
#          bash deploy/install.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="${TF_DATA_DIR:-/var/lib/ticketsfix}"
BACKUP_DIR="${TF_BACKUP_DIR:-/var/backups/ticketsfix}"
SERVICE_NAME="ticketsfix"
SERVICE_USER="ticketsfix"

DOMAIN="${DOMAIN:-}"
LE_EMAIL="${LE_EMAIL:-}"
ADMIN_EMAIL="${ADMIN_EMAIL:-}"
ADMIN_NAME="${ADMIN_NAME:-}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-}"

if [ -t 1 ]; then
  BOLD=$'\033[1m'; DIM=$'\033[2m'; RESET=$'\033[0m'
  PURPLE=$'\033[35m'; RED=$'\033[31m'; YELLOW=$'\033[33m'; GREEN=$'\033[32m'
else
  BOLD=""; DIM=""; RESET=""; PURPLE=""; RED=""; YELLOW=""; GREEN=""
fi

step() { printf '\n%s==>%s %s\n' "$PURPLE" "$RESET" "$*"; }
info() { printf '    %s\n' "$*"; }
warn() { printf '%s!%s %s\n' "$YELLOW" "$RESET" "$*"; }
fail() { printf '%sERROR:%s %s\n' "$RED" "$RESET" "$*" >&2; exit 1; }

ask() {
  local var="$1" label="$2" default="${3:-}" value
  if [ -n "${!var:-}" ]; then return; fi
  if [ -t 0 ]; then
    read -rp "$label${default:+ [$default]}: " value
    printf -v "$var" '%s' "${value:-$default}"
  else
    printf -v "$var" '%s' "$default"
  fi
}

# --------------------------------------------------------------- comprobaciones
[ "${EUID:-$(id -u)}" -eq 0 ] || fail "Ejecuta con sudo: sudo bash deploy/install.sh"
[ -f "$APP_DIR/app/main.py" ] || fail "No encuentro app/main.py en $APP_DIR"
command -v apt-get >/dev/null 2>&1 || fail "Este instalador es para Ubuntu/Debian."
case "$APP_DIR" in
  /root/*|/home/*)
    fail "Mueve el proyecto a /opt/ticketsfix antes de instalar (el servicio no puede leer /home)."
    ;;
esac

step "TicketsFix · instalación en $APP_DIR"

ask DOMAIN "Dominio (ej. ticketsfix.makotech.ch)" ""
ask LE_EMAIL "Email para el certificado HTTPS" "admin@${DOMAIN}"
ask ADMIN_EMAIL "Email del administrador" "$LE_EMAIL"
ask ADMIN_NAME "Nombre del administrador" "Administrador"

[ -n "$DOMAIN" ] || fail "Falta el dominio."
[[ "$DOMAIN" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,}$ ]] \
  || fail "Dominio no válido: $DOMAIN"
[[ "$LE_EMAIL" =~ ^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$ ]] \
  || fail "Email no válido: $LE_EMAIL"
[[ "$ADMIN_EMAIL" =~ ^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$ ]] \
  || fail "Email del administrador no válido: $ADMIN_EMAIL"

# ------------------------------------------------------------------- paquetes
step "Instalando paquetes del sistema"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
  python3 python3-venv python3-pip sqlite3 curl ca-certificates gnupg \
  rsync openssl iptables-persistent >/dev/null

if ! command -v caddy >/dev/null 2>&1; then
  step "Instalando Caddy (HTTPS automático)"
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq
  apt-get install -y -qq caddy >/dev/null
fi

# ------------------------------------------------------------- usuario y datos
step "Preparando usuario y datos"
if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --home-dir "$DATA_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
  info "Usuario de sistema creado: $SERVICE_USER"
fi
install -d -o "$SERVICE_USER" -g "$SERVICE_USER" -m 750 "$DATA_DIR" "$DATA_DIR/uploads"
chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR"
info "Datos: $DATA_DIR"

# ---------------------------------------------------------------------- swap
step "Comprobando memoria"
MEM_MB="$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)"
if [ "${MEM_MB:-0}" -lt 2000 ] && ! swapon --show | grep -q .; then
  info "Solo ${MEM_MB} MB de RAM: añadiendo 2 GB de swap"
  if ! fallocate -l 2G /swapfile 2>/dev/null; then
    dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none
  fi
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  info "Swap activada: $(swapon --show=NAME,SIZE --noheadings | tr -d '\n')"
else
  info "RAM: ${MEM_MB} MB (no hace falta swap)"
fi

# ----------------------------------------------------------------- entorno venv
step "Instalando dependencias de Python"
if [ ! -x "$APP_DIR/.venv/bin/python" ]; then
  sudo -u "$SERVICE_USER" python3 -m venv "$APP_DIR/.venv"
fi
sudo -u "$SERVICE_USER" "$APP_DIR/.venv/bin/pip" install --quiet --upgrade pip
sudo -u "$SERVICE_USER" "$APP_DIR/.venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

# --------------------------------------------------------------------- entorno
# Preservar secretos previos en re-ejecuciones (evita borrar SMTP al actualizar)
_existing_env() {
  local key="$1"
  [ -f /etc/ticketsfix.env ] || return 0
  grep -E "^${key}=" /etc/ticketsfix.env | tail -n1 | cut -d= -f2- || true
}

SMTP_HOST="${SMTP_HOST:-$(_existing_env TF_SMTP_HOST)}"
SMTP_PORT="${SMTP_PORT:-$(_existing_env TF_SMTP_PORT)}"
SMTP_TLS="${SMTP_TLS:-$(_existing_env TF_SMTP_TLS)}"
SMTP_USER="${SMTP_USER:-$(_existing_env TF_SMTP_USER)}"
SMTP_PASSWORD="${SMTP_PASSWORD:-$(_existing_env TF_SMTP_PASSWORD)}"
SMTP_FROM="${SMTP_FROM:-$(_existing_env TF_SMTP_FROM)}"
SUPPORT_EMAIL="${SUPPORT_EMAIL:-$(_existing_env TF_SUPPORT_EMAIL)}"
REGISTRATION_OPEN="${REGISTRATION_OPEN:-$(_existing_env TF_REGISTRATION_OPEN)}"
VERIFY_HOURS="${VERIFY_HOURS:-$(_existing_env TF_VERIFY_HOURS)}"
INTAKE_API_KEY="${INTAKE_API_KEY:-$(_existing_env TF_INTAKE_API_KEY)}"
INTAKE_COMPANY_ID="${INTAKE_COMPANY_ID:-$(_existing_env TF_INTAKE_COMPANY_ID)}"
INTAKE_COMPANY_SLUG="${INTAKE_COMPANY_SLUG:-$(_existing_env TF_INTAKE_COMPANY_SLUG)}"
INTAKE_ACTOR_EMAIL="${INTAKE_ACTOR_EMAIL:-$(_existing_env TF_INTAKE_ACTOR_EMAIL)}"
INTAKE_ACTOR_NAME="${INTAKE_ACTOR_NAME:-$(_existing_env TF_INTAKE_ACTOR_NAME)}"
INTAKE_KEY_CREATED=""
if [ -z "$INTAKE_API_KEY" ]; then
  INTAKE_API_KEY="$(openssl rand -hex 24)"
  INTAKE_KEY_CREATED=1
fi

cat > /etc/ticketsfix.env <<EOF
TF_DATA_DIR=$DATA_DIR
TF_DB=$DATA_DIR/tickets.db
TF_UPLOAD_DIR=$DATA_DIR/uploads
TF_SEED=0
TF_DEMO=0
TF_COOKIE_SECURE=1
TF_SESSION_DAYS=7
TF_PUBLIC_URL=https://$DOMAIN
TF_REGISTRATION_OPEN=${REGISTRATION_OPEN:-1}
TF_VERIFY_HOURS=${VERIFY_HOURS:-24}
EOF

if [ -n "${SUPPORT_EMAIL:-}" ]; then
  printf 'TF_SUPPORT_EMAIL=%s\n' "$SUPPORT_EMAIL" >> /etc/ticketsfix.env
fi

if [ -n "${SMTP_HOST:-}" ]; then
  cat >> /etc/ticketsfix.env <<EOF
TF_SMTP_HOST=$SMTP_HOST
TF_SMTP_PORT=${SMTP_PORT:-465}
TF_SMTP_TLS=${SMTP_TLS:-ssl}
TF_SMTP_USER=$SMTP_USER
TF_SMTP_PASSWORD=$SMTP_PASSWORD
TF_SMTP_FROM=${SMTP_FROM:-$SMTP_USER}
EOF
else
  info "Sin SMTP: los correos de verificación quedarán en el outbox (no se envían)."
fi

# ------------------------------------------------------------------ intake
# Clave para que makotech.ch/api/contact.php cree tickets vía /api/intake/contact.
cat >> /etc/ticketsfix.env <<EOF
TF_INTAKE_API_KEY=$INTAKE_API_KEY
EOF
if [ -n "${INTAKE_COMPANY_ID:-}" ]; then
  printf 'TF_INTAKE_COMPANY_ID=%s\n' "$INTAKE_COMPANY_ID" >> /etc/ticketsfix.env
fi
if [ -n "${INTAKE_COMPANY_SLUG:-}" ]; then
  printf 'TF_INTAKE_COMPANY_SLUG=%s\n' "$INTAKE_COMPANY_SLUG" >> /etc/ticketsfix.env
fi
if [ -n "${INTAKE_ACTOR_EMAIL:-}" ]; then
  printf 'TF_INTAKE_ACTOR_EMAIL=%s\n' "$INTAKE_ACTOR_EMAIL" >> /etc/ticketsfix.env
fi
if [ -n "${INTAKE_ACTOR_NAME:-}" ]; then
  printf 'TF_INTAKE_ACTOR_NAME=%s\n' "$INTAKE_ACTOR_NAME" >> /etc/ticketsfix.env
fi

cat >> /etc/ticketsfix.env <<EOF
PYTHONUNBUFFERED=1
PYTHONDONTWRITEBYTECODE=1
EOF
chown root:"$SERVICE_USER" /etc/ticketsfix.env
chmod 640 /etc/ticketsfix.env

# --------------------------------------------------------------------- systemd
step "Creando el servicio systemd"
cat > "/etc/systemd/system/$SERVICE_NAME.service" <<EOF
[Unit]
Description=TicketsFix
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$APP_DIR
EnvironmentFile=/etc/ticketsfix.env
ExecStart=$APP_DIR/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1 --workers 1
Restart=always
RestartSec=3
TimeoutStopSec=20
UMask=0027
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectControlGroups=true
RestrictSUIDSGID=true
ReadWritePaths=$DATA_DIR

[Install]
WantedBy=multi-user.target
EOF

# ----------------------------------------------------------------------- Caddy
step "Configurando Caddy para $DOMAIN"
if [ -f /etc/caddy/Caddyfile ] && ! grep -q "reverse_proxy 127.0.0.1:8000" /etc/caddy/Caddyfile; then
  cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.bak.$(date +%s)"
fi
cat > /etc/caddy/Caddyfile <<EOF
# Generado por TicketsFix · $(date -u +%Y-%m-%dT%H:%M:%SZ)
$DOMAIN {
	encode gzip
	header Strict-Transport-Security "max-age=31536000; includeSubDomains"
	# Límite de cuerpo: evita OOM del worker con payloads gigantes
	request_body {
		max_size 20mb
	}
	reverse_proxy 127.0.0.1:8000
}
EOF
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 \
  || fail "Caddy no pudo validar /etc/caddy/Caddyfile. Revisa la configuración."

# -------------------------------------------------------------------- firewall
step "Abriendo puertos 80 y 443 en el firewall del sistema"
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null 2>&1 || true
  ufw allow 443/tcp >/dev/null 2>&1 || true
fi
if command -v iptables >/dev/null 2>&1; then
  iptables -C INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null \
    || iptables -I INPUT 1 -p tcp --dport 80 -j ACCEPT
  iptables -C INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null \
    || iptables -I INPUT 1 -p tcp --dport 443 -j ACCEPT
  netfilter-persistent save >/dev/null 2>&1 || true
fi

# ------------------------------------------------------------------ backups
step "Programando copias de seguridad diarias"
install -m 700 -o root -g root "$APP_DIR/deploy/backup.sh" /usr/local/sbin/ticketsfix-backup.sh
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
cat > /etc/systemd/system/ticketsfix-backup.service <<EOF
[Unit]
Description=Backup de TicketsFix

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/ticketsfix-backup.sh
EOF
cat > /etc/systemd/system/ticketsfix-backup.timer <<EOF
[Unit]
Description=Backup diario de TicketsFix

[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true
RandomizedDelaySec=300

[Install]
WantedBy=timers.target
EOF

# ------------------------------------------------------------- primer admin
step "Creando el administrador"
if [ -z "$ADMIN_PASSWORD" ]; then
  ADMIN_PASSWORD="$(openssl rand -hex 8)"
fi
[ "${#ADMIN_PASSWORD}" -ge 8 ] || fail "La contraseña del administrador necesita 8 caracteres."

set +e
ADMIN_OUT="$(sudo -u "$SERVICE_USER" env \
  TF_DATA_DIR="$DATA_DIR" \
  TF_DB="$DATA_DIR/tickets.db" \
  TF_UPLOAD_DIR="$DATA_DIR/uploads" \
  TF_ADMIN_PASSWORD="$ADMIN_PASSWORD" \
  "$APP_DIR/.venv/bin/python" "$APP_DIR/deploy/create_admin.py" \
    --email "$ADMIN_EMAIL" --name "$ADMIN_NAME" 2>&1)"
ADMIN_RC=$?
set -e

printf '    %s\n' "$ADMIN_OUT"
if [ "$ADMIN_RC" -eq 2 ]; then
  ADMIN_PASSWORD=""
elif [ "$ADMIN_RC" -ne 0 ]; then
  fail "No se pudo crear el administrador."
fi

# ------------------------------------------------------------------- arranque
step "Arrancando servicios"
systemctl daemon-reload
systemctl enable "$SERVICE_NAME" >/dev/null 2>&1
systemctl restart "$SERVICE_NAME" || true
systemctl enable --now ticketsfix-backup.timer >/dev/null 2>&1
systemctl enable caddy >/dev/null 2>&1
systemctl restart caddy || true

if ! systemctl is-active --quiet caddy; then
  warn "Caddy no está activo. Últimas líneas:"
  journalctl -u caddy -n 30 --no-pager || true
fi

ok=0
for _ in $(seq 1 20); do
  if curl -fsS --max-time 2 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 1
done
if [ "$ok" -ne 1 ]; then
  warn "El servicio no responde en 127.0.0.1:8000. Últimas líneas:"
  journalctl -u "$SERVICE_NAME" -n 40 --no-pager || true
  fail "Corrige el error anterior y vuelve a ejecutar el instalador."
fi

# -------------------------------------------------------------------- resumen
printf '\n%s============================================================%s\n' "$GREEN" "$RESET"
printf '%s TicketsFix instalado%s\n' "$BOLD" "$RESET"
printf '%s============================================================%s\n' "$GREEN" "$RESET"
printf ' URL:        https://%s\n' "$DOMAIN"
printf ' Admin:      %s\n' "$ADMIN_EMAIL"
if [ -n "$ADMIN_PASSWORD" ]; then
  printf ' Contraseña: %s%s%s   (guárdala ahora)\n' "$BOLD" "$ADMIN_PASSWORD" "$RESET"
else
  printf ' Contraseña: (el administrador ya existía; no se cambió)\n'
fi
printf '\n Servicio:   systemctl status %s\n' "$SERVICE_NAME"
printf ' Logs:       journalctl -u %s -f\n' "$SERVICE_NAME"
printf ' Datos:      %s\n' "$DATA_DIR"
printf ' Backups:    %s (diario, 14 días)\n' "$BACKUP_DIR"
if [ -n "$INTAKE_KEY_CREATED" ]; then
  printf ' Intake key: %s\n' "$INTAKE_API_KEY"
  printf '             (cópiala a ticketsfix_api_key en api/mail-config.php de makotech.ch)\n'
else
  printf ' Intake key: ya configurada en /etc/ticketsfix.env\n'
fi
printf '\n %sFalta un paso manual:%s en la consola de Oracle abre los puertos\n' "$YELLOW" "$RESET"
printf ' 80 y 443/TCP en la Security List de la VCN (origen 0.0.0.0/0).\n'
printf ' Sin eso, Let'\''s Encrypt no podrá emitir el certificado.\n'
printf '%s============================================================%s\n\n' "$GREEN" "$RESET"
