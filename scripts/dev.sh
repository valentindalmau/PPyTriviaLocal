#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ ! -x .venv/bin/python ]]; then
  echo "Falta .venv. Ejecutá primero ./scripts/setup.sh" >&2
  exit 1
fi

.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn backend.app.main:app \
  --host 127.0.0.1 --port 8000 --reload &
backend_pid=$!
trap 'kill "$backend_pid" 2>/dev/null || true' EXIT INT TERM

printf 'Backend:  http://127.0.0.1:8000\nFrontend: http://127.0.0.1:5173\n'
(cd frontend && npm run dev)

