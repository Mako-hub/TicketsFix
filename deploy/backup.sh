#!/usr/bin/env bash
# Copia de seguridad diaria de TicketsFix: base SQLite (verificada) + adjuntos.
# Instalado por deploy/install.sh en /usr/local/sbin/ticketsfix-backup.sh
set -euo pipefail

DATA_DIR="${TF_DATA_DIR:-/var/lib/ticketsfix}"
DEST="${TF_BACKUP_DIR:-/var/backups/ticketsfix}"
KEEP_DAYS="${TF_BACKUP_DAYS:-14}"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
DB_SRC="$DATA_DIR/tickets.db"

mkdir -p "$DEST"
chmod 700 "$DEST"

if [ ! -f "$DB_SRC" ]; then
  echo "ERROR: No existe la base de datos en $DB_SRC" >&2
  exit 1
fi

RAW_OUT="$DEST/tickets-$STAMP.db"
sqlite3 "$DB_SRC" ".backup '$RAW_OUT'"

# Verificar integridad del snapshot antes de comprimirlo
CHECK="$(sqlite3 "$RAW_OUT" "PRAGMA integrity_check;")"
if [ "$CHECK" != "ok" ]; then
  rm -f "$RAW_OUT"
  echo "ERROR: PRAGMA integrity_check falló sobre $RAW_OUT: $CHECK" >&2
  exit 2
fi

gzip -f "$RAW_OUT"
DB_SIZE="$(du -h "$RAW_OUT.gz" | awk '{print $1}')"

if [ -d "$DATA_DIR/uploads" ] && [ -n "$(ls -A "$DATA_DIR/uploads" 2>/dev/null)" ]; then
  tar -C "$DATA_DIR" -czf "$DEST/uploads-$STAMP.tar.gz" uploads
fi

find "$DEST" -type f -mtime "+$KEEP_DAYS" -delete
echo "Backup verificado en $DEST ($STAMP · DB $DB_SIZE)"
