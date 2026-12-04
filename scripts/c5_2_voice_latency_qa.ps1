# C5.2 local-only latency profile benchmark QA.
# Reads only synthetic files under temporary test directories. Never uploads
# owner logs or talks to Groq, Ollama, microphone, or the audio mixer.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C5.2] Testing numeric-only Supertonic profile parsing, privacy and CLI...'
    & python -m unittest discover -s tests -p 'test_c5_2_voice_latency_benchmark.py' -v
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.2] Latency audit QA FAILED.' -ForegroundColor Red
        exit 1
    }
    $files = @(
        'satou/voice/supertonic_latency_benchmark_c52.py',
        'tests/test_c5_2_voice_latency_benchmark.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.2] Python syntax FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C5.2] Running C5.1 Supertonic, C4.3 desktop, gesture and memory regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_1_supertonic_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.2] Previously accepted regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C5.2] Local-only latency benchmark and all regressions PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
