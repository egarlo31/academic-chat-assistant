#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR/frontend"

if ! command -v npm >/dev/null 2>&1; then
  echo "npm no está disponible en PATH. Instala Node.js 18+ para ejecutar las pruebas del frontend." >&2
  exit 127
fi

exec npm run test:run -- "$@"
