#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

(cd frontend && npm run build)
.venv/bin/python -m alembic upgrade head
printf 'Build listo. Ejecutá ./scripts/start.sh\n'

