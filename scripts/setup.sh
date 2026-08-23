#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
(cd frontend && npm install)
.venv/bin/python -m alembic upgrade head

printf '\ncultura-local quedó instalado.\nIniciá el entorno con ./scripts/dev.sh\n'

