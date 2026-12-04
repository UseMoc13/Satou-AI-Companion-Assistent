# Capri CUI selected offline regression. No physical camera/mic/keyboard actions.
$ErrorActionPreference = 'Stop'
Push-Location (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
try {
    $patterns = @(
        'test_capri_cui_foundation.py',
        'test_capri_screen_cui.py',
        'test_gesture*_cui.py',
        'test_c16_g233*.py',
        'test_c16_g231_mic_owner_protocol.py',
        'test_c16_g16_unified_voice_gesture_source_contract.py',
        'test_c16_g15_capri_gesture_settings.py'
    )
    foreach ($pattern in $patterns) {
        Write-Host "[CUI QA] $pattern"
        & python -m unittest discover -s tests -p $pattern -v
        if ($LASTEXITCODE -ne 0) { exit 1 }
    }
    & python -m satou.control.gesture_qa_bundle_g9 --offline
    if ($LASTEXITCODE -ne 0) { exit 1 }
    & dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    if ($LASTEXITCODE -ne 0) { exit 1 }
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\capri_companion_finalization_qa.ps1
    if ($LASTEXITCODE -ne 0) { exit 1 }
    Write-Host '[CUI QA] Selected offline suites and desktop build PASS.'
} finally { Pop-Location }
