#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$SCRIPT_DIR}"

cd "$PROJECT_ROOT/frontend"
if [ ! -d node_modules ] || ! node -e "require('@rollup/rollup-linux-x64-gnu')" >/dev/null 2>&1; then
  echo "Installing frontend dependencies for current Linux runtime..."
  npm install
fi
exec npm run dev -- "$@"
