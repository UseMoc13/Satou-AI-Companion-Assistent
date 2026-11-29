# C4.1 Camera Preview UX: synthetic theme cohesion + accepted gesture QA.
# Camera never starts; mouse/keyboard injection never runs. Dotnet build
# verifies new WinForms Settings painter without launching the desktop.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $groups = @(
        'test_c4_1_camera_preview_ui_polish.py',
        'test_c16_g243_preview_window.py',
        'test_c16_g244_preview_themes.py',
        'test_c16_g245a_preview_hover_controls.py',
        'test_c16_g245b_gesture_state_feedback.py',
        'test_c16_g25_checkpoint_contract.py'
    )
    foreach ($group in $groups) {
        Write-Host ''
        Write-Host ('[C4.1] Running offline ' + $group)
        & python -m unittest discover -s tests -p $group -v
        if ($LASTEXITCODE -ne 0) {
            Write-Host ('[C4.1] FAILED: ' + $group) -ForegroundColor Red
            exit 1
        }
    }
    $files = @(
        'satou/control/gesture_preview_hover_g245a.py',
        'satou/control/gesture_preview_window_g243.py',
        'satou/control/gesture_preview_themes_g244.py',
        'tests/test_c4_1_camera_preview_ui_polish.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.1] Python syntax FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C4.1] Building WinForms Settings (no avatar/gesture launch)...'
    & dotnet build 'apps/satou-desktop/Satou.Desktop.csproj' --nologo --verbosity quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.1] WinForms build FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C4.1] Running accepted C3.3 memory + companion regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c3c_memory_audit_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C4.1] Prior C3.3 regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C4.1] Offline UI + gesture + companion QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
