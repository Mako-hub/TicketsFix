#!/usr/bin/env bash
# Restaura una copia de seguridad de TicketsFix de forma segura (compatible WAL).
#
# Uso:
#   sudo bash deploy/restore.sh /var/backups/ticketsfix/tickets-YYYYMMDD-HHMMSS.db.gz
#   TF_DATA_DIR=/tmp/test SKIP_SYSTEMD=1 bash deploy/restore.sh /tmp/bak/tickets-....db.gz
set -euo pipefail

ARCHIVE="${1:-}"
DATA_DIR="${TF_DATA_DIR:-/var/lib/ticketsfix}"
SERVICE_NAME="${TF_SERVICE_NAME:-ticketsfix}"
SERVICE_USER="${TF_SERVICE_USER:-ticketsfix}"
SKIP_SYSTEMD="${SKIP_SYSTEMD:-0}"

if [ -z "$ARCHIVE" ] || [ ! -f "$ARCHIVE" ]; then
  echo "Uso: $0 /ruta/al/backup.db[.gz]" >&2
  exit 1
fi

mkdir -p "$DATA_DIR"
TMP_DB="$(mktemp "${DATA_DIR}/.restore.XXXXXX.db")"
trap 'rm -f "$TMP_DB"' EXIT

case "$ARCHIVE" in
  *.gz) gzip -dc "$ARCHIVE" > "$TMP_DB" ;;
  *)    cp "$ARCHIVE" "$TMP_DB" ;;
esac

# Verificar integridad y claves foráneas ANTES de tocar la DB en producción
INT_CHECK="$(sqlite3 "$TMP_DB" "PRAGMA integrity_check;")"
if [ "$INT_CHECK" != "ok" ]; then
  echo "ERROR: backup corrupto (integrity_check=$INT_CHECK)" >&2
  exit 2
fi
FK_CHECK="$(sqlite3 "$TMP_DB" "PRAGMA foreign_keys=ON; PRAGMA foreign_key_check;")"
if [ -n "$FK_CHECK" ]; then
  echo "ERROR: backup con claves foráneas rotas: $FK_CHECK" >&2
  exit 3
fi

TARGET="$DATA_DIR/tickets.db"

if [ "$SKIP_SYSTEMD" != "1" ] && command -v systemctl >/dev/null 2>&1; then
  systemctl stop "$SERVICE_NAME" || true
fi

# Respaldo de seguridad de la DB actual y limpieza de WAL/SHM viejos (evita replay)
if [ -f "$TARGET" ]; then
  cp "$TARGET" "${TARGET}.pre-restore.$(date -u +%Y%m%d-%H%M%S)"
fi
rm -f "${TARGET}-wal" "${TARGET}-shm"

mv "$TMP_DB" "$TARGET"
chmod 640 "$TARGET" || true
if [ "$SKIP_SYSTEMD" != "1" ] && id -u "$SERVICE_USER" >/dev/null 2>&1; then
  chown "$SERVICE_USER:$SERVICE_USER" "$TARGET"
fi

# Verificación final sobre el archivo ya en su sitio
sqlite3 "$TARGET" "PRAGMA journal_mode=WAL;" >/dev/null
POST_CHECK="$(sqlite3 "$TARGET" "PRAGMA integrity_check;")"
if [ "$POST_CHECK" != "ok" ]; then
  echo "ERROR: verificación post-restore falló: $POST_CHECK" >&2
  exit 4
fi

if [ "$SKIP_SYSTEMD" != "1" ] && command -v systemctl >/dev/null 2>&1; then
  systemctl start "$SERVICE_NAME"
fi

COUNTS="$(sqlite3 "$TARGET" "SELECT 'users=' || (SELECT COUNT(*) FROM users) || ' tickets=' || (SELECT COUNT(*) FROM tickets) || ' clients=' || (SELECT COUNT(*) FROM clients);")"
echo "Restore completado en $TARGET ($COUNTS)"
