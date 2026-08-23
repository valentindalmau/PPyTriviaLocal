#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ ! -f frontend/dist/index.html ]]; then
  echo "Falta el frontend compilado. Ejecutá ./scripts/build.sh" >&2
  exit 1
fi

.venv/bin/python -m alembic upgrade head
exec .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

