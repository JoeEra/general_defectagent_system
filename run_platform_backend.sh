#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$SCRIPT_DIR}"
export ENV_FILE="${ENV_FILE:-$PROJECT_ROOT/.env.server}"

if [ ! -f "$ENV_FILE" ]; then
  echo "Environment file not found: $ENV_FILE. Copy .env.server.example to .env.server first." >&2
  exit 1
fi

cd "$PROJECT_ROOT"
python -m alembic upgrade head

exec python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "${PORT:-8080}" "$@"
