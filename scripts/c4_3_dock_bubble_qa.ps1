# C4.3 dock-safe hover/composer, avatar Always On Top, and real bubble expiry.
# Tests are synthetic/offline: no webcam, pointer injection, voice, Groq, web
# or real owner memory. This script does not start the live Capri avatar.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C4.3] Validating no-revive UI and topmost wiring...'
    & python -m unittest discover -s tests -p 'test_c4_3_dock_bubble_wiring.py' -v
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.3] Bubble/topmost wiring FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C4.3] Running C4.2 desktop geometry smoke + C4.1/gesture/companion regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c4_2_dock_chat_layout_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.3] Desktop smoke or regression FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C4.3] Dock-safe overlay, fixed bubble expiry, Always-On-Top QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
