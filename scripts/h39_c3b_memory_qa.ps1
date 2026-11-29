# H39-C3.2: owner-visible memory correction review; offline QA.
# Isolated SQLite only. No API calls, avatar, Groq or user's real database.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C3.2] Correcting owner-entered memory: offline tests...'
    & python -m unittest discover -s tests -p 'test_h39c3b_memory_correction_review.py' -v
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.2] Correction QA FAILED.' -ForegroundColor Red
        exit 1
    }
    $files = @(
        'satou/memory/capri_manual_consent_h39ne1e7k.py',
        'satou/memory/capri_memory_messages_c3b.py',
        'satou/memory/capri_fact_validation_c3a.py',
        'satou/voice/engine.py',
        'tests/test_h39c3b_memory_correction_review.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.2] Python compile FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C3.2] Running C3.1 and C2/C1/B regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c3a_memory_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.2] Regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C3.2] Offline memory correction QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
