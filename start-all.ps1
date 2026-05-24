# T Ai — RAG Application Startup Script
# Runs both Backend and Frontend simultaneously (ASCII only to prevent PS encoding issues)

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  T Ai RAG System Startup (Backend + Frontend)" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# 1. Check PostgreSQL
Write-Host "`n[1/3] Checking PostgreSQL status..." -ForegroundColor Yellow
$pgCheck = Test-NetConnection -ComputerName localhost -Port 5433 -InformationLevel Quiet 2>$null
$pgCheck5432 = Test-NetConnection -ComputerName localhost -Port 5432 -InformationLevel Quiet 2>$null

if (-not $pgCheck -and -not $pgCheck5432) {
    Write-Host "  [!] PostgreSQL is NOT running. Attempting to start PostgreSQL service..." -ForegroundColor Yellow
    try {
        # Attempt to start service. If access is denied, request elevation
        Start-Process powershell -Verb RunAs -ArgumentList "Start-Service postgresql*" -Wait -WindowStyle Hidden
        
        # Wait a moment and re-check ports
        Start-Sleep -Seconds 2
        $pgCheck = Test-NetConnection -ComputerName localhost -Port 5433 -InformationLevel Quiet 2>$null
        $pgCheck5432 = Test-NetConnection -ComputerName localhost -Port 5432 -InformationLevel Quiet 2>$null
        
        if (-not $pgCheck -and -not $pgCheck5432) {
            throw "Failed to verify PostgreSQL is listening on port 5432 or 5433."
        }
    } catch {
        Write-Host "  [!] Could not start PostgreSQL: $_" -ForegroundColor Red
        Write-Host "  Please start the PostgreSQL service manually or run this script as Administrator." -ForegroundColor Red
        Read-Host "Press Enter to exit"
        exit 1
    }
}
Write-Host "  [OK] PostgreSQL is running" -ForegroundColor Green

# 2. Start FastAPI Backend in a new window
Write-Host "`n[2/3] Starting RAG Backend in a new window..." -ForegroundColor Yellow
$backendPath = "$PSScriptRoot\chatbot-dashboard\backend"
$backendCmd = "python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload"

# Run in a new PowerShell window
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$backendPath'; $backendCmd" -WindowStyle Normal

Write-Host "  [OK] Backend started at http://localhost:8000" -ForegroundColor Green

# 3. Open Frontend in default browser
Write-Host "`n[3/3] Opening Frontend in default web browser..." -ForegroundColor Yellow
$frontendPath = "$PSScriptRoot\chatbot-dashboard\index.html"
if (Test-Path $frontendPath) {
    Start-Process $frontendPath
    Write-Host "  [OK] Frontend launched successfully" -ForegroundColor Green
} else {
    Write-Host "  [!] Frontend index.html not found" -ForegroundColor Red
}

Write-Host "`n==================================================" -ForegroundColor Green
Write-Host "  T Ai RAG System started successfully!" -ForegroundColor Green
Write-Host "  You can monitor backend logs in the other window." -ForegroundColor Gray
Write-Host "==================================================" -ForegroundColor Green
