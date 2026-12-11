$ErrorActionPreference = "Stop"
$RootDir = $PSScriptRoot

Write-Host "=== NovaLocal AI: Offline Multimodal Chatbot ===" -ForegroundColor Cyan

# Check Ollama local service
try {
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    Write-Host "[OK] Ollama is running locally." -ForegroundColor Green
} catch {
    Write-Host "[INFO] Starting Ollama serve in background..." -ForegroundColor Yellow
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
}

# Launch Backend & Frontend in separate PowerShell windows
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $RootDir "start-backend.ps1")
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $RootDir "start-frontend.ps1")

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173"
Write-Host "Opened http://127.0.0.1:5173 in your browser." -ForegroundColor Green
