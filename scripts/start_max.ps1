<#
.SYNOPSIS
    One-click launcher for the complete MAX + AI Kingdom local stack:
    Ollama (D:\Ollama), AI Kingdom Backend (8010), and MAX API + Web UI (8000/5173).
#>
param(
    [switch] $OpenBrowser
)

$ErrorActionPreference = "Stop"
$Root = "D:\AI_KINGDOM"
$VenvScripts = Join-Path $Root "JARVIS\openjarvis\.venv\Scripts"

# 1. Start Ollama on D: drive if not already listening on 11434
$ollamaUp = Test-NetConnection -ComputerName 127.0.0.1 -Port 11434 -InformationLevel Quiet -WarningAction SilentlyContinue
if (-not $ollamaUp -and (Test-Path "D:\Ollama\ollama.exe")) {
    Write-Host "[1/3] Starting Ollama (D:\Ollama\models)..." -ForegroundColor Cyan
    $env:OLLAMA_MODELS = "D:\Ollama\models"
    $env:OLLAMA_FLASH_ATTENTION = "0"
    $env:OLLAMA_VULKAN = "0"
    $env:OLLAMA_MAX_LOADED_MODELS = "1"
    Start-Process -FilePath "D:\Ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
}

# 2. Start AI Kingdom FastAPI Backend on 8010 if not listening
$backendUp = Test-NetConnection -ComputerName 127.0.0.1 -Port 8010 -InformationLevel Quiet -WarningAction SilentlyContinue
if (-not $backendUp) {
    Write-Host "[2/3] Starting AI Kingdom Backend (http://127.0.0.1:8010)..." -ForegroundColor Cyan
    Start-Process -FilePath (Join-Path $VenvScripts "uvicorn.exe") `
        -ArgumentList "AIKingdom.app:app --app-dir $Root\backend --host 127.0.0.1 --port 8010" `
        -WindowStyle Hidden
    Start-Sleep -Seconds 2
}

# 3. Start MAX API + Web GUI (8000 / 5173) if not listening
$maxUp = Test-NetConnection -ComputerName 127.0.0.1 -Port 8000 -InformationLevel Quiet -WarningAction SilentlyContinue
if (-not $maxUp) {
    Write-Host "[3/3] Starting MAX API + Web GUI (8000 / 5173)..." -ForegroundColor Cyan
    $guiFlag = if ($OpenBrowser) { "" } else { "--no-browser" }
    Start-Process -FilePath (Join-Path $VenvScripts "jarvis.exe") `
        -ArgumentList "gui $guiFlag".Trim() `
        -WindowStyle Hidden
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Seconds 1
        if (Test-NetConnection -ComputerName 127.0.0.1 -Port 8000 -InformationLevel Quiet -WarningAction SilentlyContinue) {
            break
        }
    }
}

Write-Host ""
Write-Host "MAX + AI Kingdom Stack Ready:" -ForegroundColor Green
Write-Host "  MAX Console:        http://127.0.0.1:8000/v1/max/ui"
Write-Host "  OpenJarvis Chat UI: http://127.0.0.1:5173"
Write-Host "  AI Kingdom API:     http://127.0.0.1:8010/health"
if ($OpenBrowser) {
    Start-Process "http://127.0.0.1:8000/v1/max/ui"
}
