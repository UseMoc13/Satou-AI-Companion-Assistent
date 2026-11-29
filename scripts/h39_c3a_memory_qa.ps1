# C3.1: local Capri manual-memory fact validation, offline only.
# No Groq, Ollama, Tavily, avatar, TTS, or user's real SQLite data.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C3.1] Memory validation QA...'
    & python -m unittest discover -s tests -p 'test_h39c3a_local_memory_fact_validation.py' -v
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.1] Memory validation FAILED.' -ForegroundColor Red
        exit 1
    }
    $files = @(
        'satou/memory/capri_fact_validation_c3a.py',
        'satou/memory/capri_manual_consent_h39ne1e7k.py',
        'tests/test_h39c3a_local_memory_fact_validation.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.1] Python syntax FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C3.1] Checking previous C2/C1/B regression...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c2_dialogue_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C3.1] Earlier regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C3.1] Offline memory and companion QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
