$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$testTemp = Join-Path $projectRoot ".tmp\pytest-$PID"
New-Item -ItemType Directory -Path $testTemp -Force | Out-Null
$env:TEMP = $testTemp
$env:TMP = $testTemp

& $python -m ruff check backend scripts
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m mypy backend/app
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m pytest --basetemp $testTemp
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Push-Location frontend
try {
    npm.cmd run lint
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    npm.cmd test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    npm.cmd run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}

Write-Host "Todos los checks locales pasaron." -ForegroundColor Green
