# C5.3 opt-in Capri Supertonic 8-vs-7/6 inference step experiment QA.
# Only synthetic WAVs/worker IPC are exercised here. Does not load ONNX,
# create actual live audio, capture a mic, send Groq text or start gesture.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    Write-Host '[C5.3] Testing explicit OFF/7/6 policy and local WAV A/B without ONNX...'
    & python -m unittest discover -s tests -p 'test_c5_3_supertonic_step_ab.py' -v
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.3] Capri experiment / WAV safety QA FAILED.' -ForegroundColor Red
        exit 1
    }
    $files = @(
        'satou/settings.py',
        'satou/voice/supertonic_step_experiment_c53.py',
        'satou/voice/supertonic_backend.py',
        'satou/voice/supertonic_ab_experiment_c53.py',
        'tests/test_c5_3_supertonic_step_ab.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.3] Python syntax FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C5.3] Running accepted C5.2/C5.1 and desktop, gesture, memory regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_2_voice_latency_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.3] Previous full regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C5.3] Capri local step A/B and all previous regressions PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
