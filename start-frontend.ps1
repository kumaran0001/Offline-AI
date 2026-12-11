$ErrorActionPreference = "Stop"
$FrontendDir = Join-Path $PSScriptRoot "frontend"
Set-Location $FrontendDir

if (-not (Test-Path ".\node_modules")) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
    npm install
}

Write-Host "Starting NovaLocal AI Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
npm run dev -- --host 127.0.0.1 --port 5173
