# H39-C1 Capri Companion: offline, bounded, no HTTP, no avatar.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $groups = @(
        'test_h39c1_companion_concise_context.py',
        'test_h39ne1f14b4_direct_answers_web.py',
        'test_h39ne1f14b3_adaptive_fast_web.py',
        'test_h39ne1f14b2_web_answer.py',
        'test_h39ne1f14b_capri_web_chat.py',
        'test_h39ne1f14b1_public_weather_intent.py'
    )
    foreach ($pattern in $groups) {
        Write-Host ""
        Write-Host ("[C1] Running " + $pattern)
        & python -m unittest discover -s tests -p $pattern -v
        if ($LASTEXITCODE -ne 0) {
            Write-Host ("[C1] FAILED: " + $pattern) -ForegroundColor Red
            exit 1
        }
    }
    $files = @(
        'satou/core/capri_companion_compact_c1.py',
        'satou/core/groq_chat_gateway_h39.py',
        'satou/core/groq_dialogue_grounding_h39.py',
        'satou/tools/capri_web_chat_h39ne1f14b.py',
        'satou/voice/engine.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C1] Python syntax FAILED' -ForegroundColor Red
        exit 1
    }
    Write-Host ""
    Write-Host '[C1] Offline companion QA PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
