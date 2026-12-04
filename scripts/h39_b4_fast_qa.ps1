# H39-NE1F14B.4 - fast and completely offline PowerShell QA
# No avatar, Groq, Ollama, Tavily, BMKG HTTP, model, TTS or database calls.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $groups = @(
        'test_h39ne1f14b4_direct_answers_web.py',
        'test_h39ne1f14b3_adaptive_fast_web.py',
        'test_h39ne1f14b2_web_answer.py',
        'test_h39ne1f14b_capri_web_chat.py',
        'test_h39ne1f14b1_public_weather_intent.py'
    )
    foreach ($pattern in $groups) {
        Write-Host ""
        Write-Host ("[B.4] Running " + $pattern)
        & python -m unittest discover -s tests -p $pattern -v
        if ($LASTEXITCODE -ne 0) {
            Write-Host ("[B.4] FAIL: " + $pattern) -ForegroundColor Red
            exit 1
        }
    }
    $files = @(
        'satou/tools/capri_web_chat_h39ne1f14b.py',
        'satou/tools/capri_web_policy_h39ne1f14a.py',
        'satou/voice/capri_guided_speech_h39ne1f7.py',
        'satou/voice/engine.py',
        'tests/test_h39ne1f14b4_direct_answers_web.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[B.4] FAIL: Python syntax.' -ForegroundColor Red
        exit 1
    }
    Write-Host ""
    Write-Host '[B.4] Fast offline regression PASS.' -ForegroundColor Green
    exit 0
} finally {
    Pop-Location
}
