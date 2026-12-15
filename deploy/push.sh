#!/usr/bin/env bash
# Sube el proyecto a un servidor y ejecuta el instalador en una sola orden.
#
# Uso:
#   ./deploy/push.sh ubuntu@IP_PUBLICA ~/ruta/a/la/clave.key
#
# Requiere rsync y ssh en tu equipo. El usuario remoto debe tener sudo.
set -euo pipefail

HOST="${1:-}"
KEY="${2:-}"

if [ -z "$HOST" ] || [ -z "$KEY" ]; then
  echo "Uso: $0 usuario@ip /ruta/a/la/clave.key" >&2
  echo "Ejemplo: $0 ubuntu@203.0.113.10 ~/Downloads/ssh-key.key" >&2
  exit 1
fi
[ -f "$KEY" ] || { echo "No encuentro la clave: $KEY" >&2; exit 1; }

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ -x "$APP_DIR/.venv/bin/python" ]; then
  echo "==> Verificando suite de tests antes de desplegar"
  "$APP_DIR/.venv/bin/python" -m pytest -q
fi

echo "==> Subiendo $APP_DIR a $HOST:/opt/ticketsfix"
rsync -az --delete --rsync-path="sudo rsync" \
  -e "ssh -i \"$KEY\" -o StrictHostKeyChecking=accept-new" \
  --exclude '.venv' --exclude 'data' --exclude '__pycache__' \
  --exclude '.pytest_cache' --exclude '.ruff_cache' --exclude '.git' \
  --exclude 'docs/makotech-ecosystem-promo.mp4' \
  "$APP_DIR/" "$HOST:/opt/ticketsfix/"

echo "==> Ejecutando el instalador en el servidor"
ssh -t -i "$KEY" "$HOST" "sudo bash /opt/ticketsfix/deploy/install.sh"
