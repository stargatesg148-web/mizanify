# MIZANIFY - Manual Test Backend launcher (ISOLATED test database only)
# Starts the FastAPI backend against backend/manual_test.db.
# REFUSES to run against the operational database (mizanify.db).
# Binds to 127.0.0.1 only (not exposed to the external network).

$ErrorActionPreference = "Stop"

$backendDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$testDb     = Join-Path $backendDir "manual_test.db"
$operDb     = Join-Path $backendDir "mizanify.db"

$resolved  = [System.IO.Path]::GetFullPath($testDb)
$operPath  = [System.IO.Path]::GetFullPath($operDb)

if ($resolved -eq $operPath -or (Split-Path $resolved -Leaf).ToLower() -eq "mizanify.db") {
    Write-Host "REFUSED: target resolves to the operational database. Aborting." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path -LiteralPath $resolved)) {
    Write-Host "Test database not found: $resolved" -ForegroundColor Red
    Write-Host "Create it first:  python seed_manual_test.py --reset" -ForegroundColor Yellow
    exit 1
}

$env:DATABASE_URL  = "sqlite:///$($resolved -replace '\\','/')"
$env:BCRYPT_ROUNDS = "4"
$env:AI_ENABLED    = "false"
$env:DEBUG         = "true"

Write-Host "MIZANIFY manual-test backend" -ForegroundColor Cyan
Write-Host "  DATABASE_URL = $env:DATABASE_URL"
Write-Host "  URL          = http://127.0.0.1:8000"
Write-Host "  Docs         = http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C to stop." -ForegroundColor Yellow

Set-Location -LiteralPath $backendDir
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000