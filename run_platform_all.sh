#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$SCRIPT_DIR}"
RUNTIME_ROOT="${RUNTIME_ROOT:-$(cd "$PROJECT_ROOT/.." && pwd)/platform_runtime}"
BACKEND_PORT="${BACKEND_PORT:-8080}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

cd "$PROJECT_ROOT"

export PORT="$BACKEND_PORT"
export DATA_DIR="${DATA_DIR:-${RUNTIME_ROOT}}"
export DATABASE_URL="${DATABASE_URL:-sqlite:///${RUNTIME_ROOT}/platform.db}"
export VITE_API_PROXY_TARGET="${VITE_API_PROXY_TARGET:-http://127.0.0.1:${BACKEND_PORT}}"
export ENABLE_REAL_LLM="${ENABLE_REAL_LLM:-true}"
export ENABLE_MODEL_ASSET_EXECUTION="${ENABLE_MODEL_ASSET_EXECUTION:-true}"
export ENABLE_REAL_TRAINING="${ENABLE_REAL_TRAINING:-true}"
export HF_MIRROR_ENDPOINT="${HF_MIRROR_ENDPOINT:-https://hf-mirror.com}"
if [ -n "${HF_ENDPOINT:-}" ]; then
  case "$HF_ENDPOINT" in
    http://*|https://*) export HF_ENDPOINT ;;
    *) export HF_ENDPOINT="https://${HF_ENDPOINT}" ;;
  esac
else
  unset HF_ENDPOINT
fi
case "$HF_MIRROR_ENDPOINT" in
  http://*|https://*) ;;
  *) export HF_MIRROR_ENDPOINT="https://${HF_MIRROR_ENDPOINT}" ;;
esac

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

cleanup() {
  if [ -n "${BACKEND_PID:-}" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  if [ -n "${FRONTEND_PID:-}" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

echo "[1/2] Starting backend: http://0.0.0.0:${BACKEND_PORT}"
echo "Data dir: $DATA_DIR"
echo "Database: $DATABASE_URL"
if [ -n "${HF_ENDPOINT:-}" ]; then
  echo "Hugging Face endpoint: ${HF_ENDPOINT:-}"
else
  echo "Hugging Face endpoint: auto-detect official, fallback to ${HF_MIRROR_ENDPOINT:-https://hf-mirror.com}"
fi
python -m alembic upgrade head
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "$BACKEND_PORT" &
BACKEND_PID=$!

echo "[2/2] Starting frontend: http://0.0.0.0:${FRONTEND_PORT}"
(
  cd "$PROJECT_ROOT/frontend"
  if [ ! -d node_modules ] || ! node -e "require('@rollup/rollup-linux-x64-gnu')" >/dev/null 2>&1; then
    echo "Installing frontend dependencies for current Linux runtime..."
    npm install
  fi
  VITE_API_PROXY_TARGET="$VITE_API_PROXY_TARGET" npm run dev -- --port "$FRONTEND_PORT"
) &
FRONTEND_PID=$!

echo
echo "Frontend URL: http://SERVER_IP:${FRONTEND_PORT}"
echo "Backend URL:  http://SERVER_IP:${BACKEND_PORT}"
echo "Press Ctrl+C to stop both services."
echo

wait -n "$BACKEND_PID" "$FRONTEND_PID"
