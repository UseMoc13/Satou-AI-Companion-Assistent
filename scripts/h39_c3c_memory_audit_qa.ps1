# H39 C3.3: read-only local Capri/shared memory provenance QA.
# All new tests use synthetic temporary SQLite data. No real user DB,
# cloud, web, audio, avatar or saved memory is touched.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C3.3] Read-only memory provenance tests...'
    & python -m unittest discover -s tests -p 'test_h39c3c_readonly_memory_audit.py' -v
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.3] Memory provenance QA FAILED.' -ForegroundColor Red
        exit 1
    }

    $files = @(
        'satou/memory/capri_memory_audit_c3c.py',
        'satou/memory/capri_manual_consent_h39ne1e7k.py',
        'satou/memory/capri_memory_messages_c3b.py',
        'satou/voice/engine.py',
        'tests/test_h39c3c_readonly_memory_audit.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.3] Python syntax FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C3.3] Running C3.2/C3.1/C2/C1/B regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c3b_memory_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.3] Prior regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C3.3] Offline provenance and companion QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
