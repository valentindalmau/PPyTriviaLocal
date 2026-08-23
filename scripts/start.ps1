$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath "frontend\dist\index.html")) {
    throw "Falta el frontend compilado. Ejecutá .\scripts\build.ps1"
}

& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
