# MIZANIFY LAN-003 launcher (isolated LAN demo, loopback bind in this task).
#
# Fail-closed guards:
#  - Data dir defaults to %TEMP%\MIZANIFY_LAN_DEMO\data (OUTSIDE the project).
#  - Refuses if the data dir is inside the project tree.
#  - Refuses if a preset DATABASE_URL does not resolve EXACTLY to
#    <data-dir>\mizanify_lan_demo.db.
#  - Persistent SECRET_KEY is generated once into <data-dir>\secret.txt and
#    never printed. AI/DEBUG/ENVIRONMENT are forced to the demo profile.
#  - Single uvicorn worker (no --workers flag). Binds 127.0.0.1 in LAN-003
#    (LAN/0.0.0.0 binding requires a separate approved task).
# Usage:  .\start_lan_demo.ps1 [-Port 8000] [-DataDir <path>] [-CheckOnly]

param(
    [string]$DataDir = "",
    [int]$Port = 8000,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$backendDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $backendDir

if (-not $DataDir) { $DataDir = Join-Path $env:TEMP "MIZANIFY_LAN_DEMO\data" }
$resolvedData = [System.IO.Path]::GetFullPath($DataDir)
$expectedDb   = Join-Path $resolvedData "mizanify_lan_demo.db"

function Refuse([string]$msg) {
    Write-Host "REFUSED: $msg" -ForegroundColor Red
    exit 2
}

# Guard 1: data must live outside the project tree.
if ($resolvedData.StartsWith($projectRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    Refuse "data dir is inside the project tree ($resolvedData). Use %TEMP%\MIZANIFY_LAN_DEMO\data or another path outside $projectRoot."
}

# Guard 2: a preset DATABASE_URL must resolve exactly to the expected LAN demo DB.
if ($env:DATABASE_URL) {
    $preset = $env:DATABASE_URL
    $presetPath = $null
    if ($preset -match '^sqlite:///(.+)$') { $presetPath = $Matches[1] }
    elseif ($preset -match '^sqlite://(.+)$') { $presetPath = $Matches[1] }
    if (-not $presetPath) { Refuse "preset DATABASE_URL is not a sqlite file URL; refusing to start." }
    $presetFull = [System.IO.Path]::GetFullPath(($presetPath -replace '/', '\'))
    if (-not $presetFull.Equals($expectedDb, [System.StringComparison]::OrdinalIgnoreCase)) {
        Refuse "preset DATABASE_URL resolves to '$presetFull' but the approved LAN demo DB is '$expectedDb'. Unset DATABASE_URL or fix the path."
    }
}
if ((Split-Path $expectedDb -Leaf).ToLower() -ne "mizanify_lan_demo.db") {
    Refuse "expected DB filename check failed."
}

$logDir    = Join-Path $resolvedData "logs"
$backupDir = Join-Path (Split-Path $resolvedData -Parent) "backups"
New-Item -ItemType Directory -Force -Path $resolvedData, $logDir, $backupDir | Out-Null

# Persistent SECRET_KEY (generated once; value never printed).
$secretPath = Join-Path $resolvedData "secret.txt"
if (-not (Test-Path -LiteralPath $secretPath)) {
    $generated = python -c "import secrets; print(secrets.token_hex(32))"
    if ($LASTEXITCODE -ne 0 -or -not $generated) { Refuse "failed to generate SECRET_KEY." }
    Set-Content -LiteralPath $secretPath -Value $generated.Trim() -NoNewline -Encoding Ascii
    Write-Host "Generated persistent SECRET_KEY at $secretPath (value not shown)."
}
$secret = (Get-Content -LiteralPath $secretPath -Raw).Trim()
if ($secret.Length -lt 32) { Refuse "SECRET_KEY file is invalid (too short)." }

$env:DATABASE_URL = "sqlite:///" + ($expectedDb -replace '\\', '/')
$env:SECRET_KEY   = $secret
$env:AI_ENABLED   = "false"
$env:DEBUG        = "false"
$env:ENVIRONMENT  = "production"
$env:LOG_DIR      = $logDir
$distPath = Join-Path $projectRoot "frontend\dist"
if (Test-Path -LiteralPath (Join-Path $distPath "index.html")) {
    $env:FRONTEND_DIST_DIR = $distPath
}

Write-Host "MIZANIFY LAN demo launcher" -ForegroundColor Cyan
Write-Host "  DATABASE_URL = $env:DATABASE_URL"
Write-Host "  DATA_DIR     = $resolvedData"
Write-Host "  LOG_DIR      = $logDir"
Write-Host "  URL          = http://127.0.0.1:$Port (loopback only in LAN-003)"
Write-Host "  Workers      = 1 (single worker enforced: no --workers flag)"
Write-Host "  AI_ENABLED=false DEBUG=false ENVIRONMENT=production"
Write-Host "  Docs         = disabled (production profile)"

if ($CheckOnly) {
    Write-Host "CHECK_ONLY_OK guards passed, environment resolved, not starting server."
    exit 0
}

Set-Location -LiteralPath $backendDir
python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
