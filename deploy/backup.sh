#!/usr/bin/env bash
# Copia de seguridad diaria de TicketsFix: base SQLite + adjuntos.
# Instalado por deploy/install.sh en /usr/local/sbin/ticketsfix-backup.sh
set -euo pipefail

DATA_DIR="${TF_DATA_DIR:-/var/lib/ticketsfix}"
DEST="${TF_BACKUP_DIR:-/var/backups/ticketsfix}"
KEEP_DAYS="${TF_BACKUP_DAYS:-14}"
STAMP="$(date -u +%Y%m%d-%H%M%S)"

mkdir -p "$DEST"
chmod 700 "$DEST"

if [ -f "$DATA_DIR/tickets.db" ]; then
  sqlite3 "$DATA_DIR/tickets.db" ".backup '$DEST/tickets-$STAMP.db'"
  gzip -f "$DEST/tickets-$STAMP.db"
fi

if [ -d "$DATA_DIR/uploads" ] && [ -n "$(ls -A "$DATA_DIR/uploads" 2>/dev/null)" ]; then
  tar -C "$DATA_DIR" -czf "$DEST/uploads-$STAMP.tar.gz" uploads
fi

find "$DEST" -type f -mtime "+$KEEP_DAYS" -delete
echo "Backup completado en $DEST ($STAMP)"
