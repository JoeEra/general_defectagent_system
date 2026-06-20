#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$SCRIPT_DIR}"
RUNTIME_ROOT="${RUNTIME_ROOT:-$(cd "$PROJECT_ROOT/.." && pwd)/platform_runtime}"

export DATA_DIR="${DATA_DIR:-${RUNTIME_ROOT}}"
export DATABASE_URL="${DATABASE_URL:-sqlite:///${RUNTIME_ROOT}/platform.db}"

cd "$PROJECT_ROOT"
mkdir -p "$DATA_DIR"
OLD_RUNTIME="${PROJECT_ROOT}/data/platform_runtime"
if [ -d "$OLD_RUNTIME" ] && [ "$OLD_RUNTIME" != "$DATA_DIR" ]; then
  cp -an "$OLD_RUNTIME"/. "$DATA_DIR"/ 2>/dev/null || true
fi

if [[ "$DATABASE_URL" == sqlite:///* ]]; then
  SQLITE_PATH="${DATABASE_URL#sqlite:///}"
  mkdir -p "$(dirname "$SQLITE_PATH")"
  OLD_SQLITE_PATH="${PROJECT_ROOT}/data/platform_runtime/platform.db"
  if [ ! -f "$SQLITE_PATH" ] && [ -f "$OLD_SQLITE_PATH" ]; then
    cp "$OLD_SQLITE_PATH" "$SQLITE_PATH"
    echo "Migrated existing database to persistent runtime: $SQLITE_PATH"
  fi
fi

echo "Data dir: $DATA_DIR"
echo "Database: $DATABASE_URL"
python -m alembic upgrade head

exec python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "${PORT:-8080}" "$@"
