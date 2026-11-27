param(
    [string]$AppApk = "..\dist\AgriVoiceAI.apk",
    [string]$TestApk = "..\android\app\build\outputs\apk\androidTest\debug\app-debug-androidTest.apk",
    [string]$GcpProject = $env:GOOGLE_CLOUD_PROJECT
)

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    Write-Error "gcloud CLI is not installed. Install Google Cloud SDK and run 'gcloud auth login' first."
    exit 1
}

if ([string]::IsNullOrWhiteSpace($GcpProject)) {
    Write-Error "Set -GcpProject or `$env:GOOGLE_CLOUD_PROJECT before running Firebase Test Lab."
    exit 1
}

if (-not (Test-Path $AppApk) -or -not (Test-Path $TestApk)) {
    Write-Error "Build APKs first with: .\gradlew.bat assembleDebug assembleDebugAndroidTest"
    exit 1
}

gcloud config set project $GcpProject
gcloud firebase test android run `
    --type instrumentation `
    --app $AppApk `
    --test $TestApk `
    --device "model=Pixel2.arm,version=26,locale=en,orientation=portrait" `
    --device "model=redfin,version=30,locale=hi_IN,orientation=portrait" `
    --device "model=MediumPhone.arm,version=34,locale=te_IN,orientation=portrait" `
    --timeout 15m `
    --record-video
