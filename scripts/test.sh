#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

test_temp="$project_root/.tmp/pytest"
mkdir -p "$test_temp"
export TMPDIR="$test_temp"

.venv/bin/python -m ruff check backend scripts
.venv/bin/python -m mypy backend/app
.venv/bin/python -m pytest
(cd frontend && npm run lint && npm test && npm run build)

printf 'Todos los checks locales pasaron.\n'
