# Video Watermark Remover Setup Script for Windows (PowerShell)
$ErrorActionPreference = "Stop"

Write-Host "=== Video Watermark Remover Setup ===" -ForegroundColor Cyan

function Check-Command ($cmd) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Error: $cmd is required but not installed or not in PATH."
    }
}

Check-Command python
Check-Command ffmpeg

Write-Host "`n[1/3] Creating virtual environment..." -ForegroundColor Green
python -m venv venv
& .\venv\Scripts\Activate.ps1

Write-Host "`n[2/3] Installing dependencies..." -ForegroundColor Green
python -m pip install --upgrade pip
if (Test-Path "requirements/prod.txt") {
    pip install -r requirements/prod.txt
}
if (Test-Path "requirements/dev.txt") {
    pip install -r requirements/dev.txt
}

Write-Host "`n[3/3] Setting up config..." -ForegroundColor Green
if (-not (Test-Path "config/default.yaml")) {
    Write-Warning "config/default.yaml not found"
}
if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Copy-Item .env.example .env
        Write-Host "Created .env from .env.example" -ForegroundColor DarkGreen
    }
}

Write-Host "`nSetup complete! To run the application, run:" -ForegroundColor Green
Write-Host "  .\venv\Scripts\activate.ps1" -ForegroundColor Yellow
Write-Host "  python main.py <input.mp4> --no-auto-detect" -ForegroundColor Yellow
