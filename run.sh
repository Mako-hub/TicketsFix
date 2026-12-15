#!/usr/bin/env bash
# Start TicketsFix locally.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet -r requirements.txt
fi

HOST="${TF_HOST:-127.0.0.1}"
PORT="${TF_PORT:-8000}"
export TF_SEED="${TF_SEED:-1}"
export TF_DEMO="${TF_DEMO:-1}"

echo "TicketsFix → http://${HOST}:${PORT}"
exec .venv/bin/uvicorn app.main:app --host "$HOST" --port "$PORT" "$@"
