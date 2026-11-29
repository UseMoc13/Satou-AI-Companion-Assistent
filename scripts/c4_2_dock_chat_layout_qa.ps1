# C4.2: Capri dock/chat overlay layout safety on constrained work areas.
# Headless smoke verifies geometry; no avatar, camera, microphone,
# cloud, OS-input injection, memory access or UI automation is started.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C4.2] Running Windows headless desktop geometry smoke...'
    & dotnet run --project 'apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj' --no-launch-profile
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.2] Headless desktop overlay QA FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C4.2] Running C4.1 preview + gesture + C3.3 regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c4_1_camera_preview_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.2] Previous gesture/companion QA FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C4.2] Dock/chat overlay geometry and full regression QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
