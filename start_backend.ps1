$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location (Join-Path $Root "backend")

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created backend/.env from .env.example" -ForegroundColor Yellow
}

$lanIps = Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.InterfaceAlias -notmatch "Loopback" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object -ExpandProperty IPAddress

Write-Host "=====================================================" -ForegroundColor Green
Write-Host "  AgriVoice AI - FastAPI Backend Starting on :8000" -ForegroundColor Green
Write-Host "=====================================================" -ForegroundColor Green
Write-Host "  Local Swagger Docs : http://localhost:8000/docs"
Write-Host "  Android Emulator   : http://10.0.2.2:8000/"
foreach ($ip in $lanIps) {
    Write-Host "  Phone (Same Wi-Fi): http://${ip}:8000/" -ForegroundColor Cyan
}
Write-Host "=====================================================" -ForegroundColor Green

python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
