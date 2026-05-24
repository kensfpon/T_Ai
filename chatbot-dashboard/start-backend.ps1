# T Ai — RAG Backend Startup Script
# รัน FastAPI backend ที่ port 8000

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  T Ai RAG Backend Startup" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# Move to backend directory
Set-Location "$PSScriptRoot\backend"

# Check PostgreSQL
Write-Host "`n[1/2] ตรวจสอบ PostgreSQL..." -ForegroundColor Yellow
$pgCheck = Test-NetConnection -ComputerName localhost -Port 5433 -InformationLevel Quiet 2>$null
if (-not $pgCheck) {
    $pgCheck5432 = Test-NetConnection -ComputerName localhost -Port 5432 -InformationLevel Quiet 2>$null
    if (-not $pgCheck5432) {
        Write-Host "  [!] PostgreSQL ไม่ได้รัน — กรุณาเปิด PostgreSQL ก่อน" -ForegroundColor Red
        Read-Host "กด Enter เพื่อออก"
        exit 1
    }
}
Write-Host "  [OK] PostgreSQL รันอยู่" -ForegroundColor Green

# Start FastAPI backend
Write-Host "`n[2/2] เริ่ม FastAPI Backend (port 8000)..." -ForegroundColor Yellow
Write-Host "  URL: http://localhost:8000" -ForegroundColor Cyan
Write-Host "  Docs: http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "`n  กด Ctrl+C เพื่อหยุด backend`n" -ForegroundColor Gray

python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
