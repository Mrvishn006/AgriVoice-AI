$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "[1/3] Running FastAPI Backend Tests..." -ForegroundColor Cyan
Set-Location (Join-Path $Root "backend")
python -m pytest -v

Write-Host "[2/3] Running Android Unit Tests & Building APK..." -ForegroundColor Cyan
Set-Location (Join-Path $Root "android")
if (-not $env:JAVA_HOME -and (Test-Path "$env:USERPROFILE\.jdks\jbr-21.0.11")) {
    $env:JAVA_HOME = "$env:USERPROFILE\.jdks\jbr-21.0.11"
}
.\gradlew.bat testDebugUnitTest assembleDebug --no-daemon

Write-Host "[3/3] Updating dist/AgriVoiceAI.apk..." -ForegroundColor Cyan
Set-Location $Root
New-Item -ItemType Directory -Force -Path "dist" | Out-Null
Copy-Item "android\app\build\outputs\apk\debug\app-debug.apk" "dist\AgriVoiceAI.apk" -Force
Write-Host "Done! User-ready APK: $Root\dist\AgriVoiceAI.apk" -ForegroundColor Green
