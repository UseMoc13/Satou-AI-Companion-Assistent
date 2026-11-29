# H39-NE1F14B.3 - fast offline QA for Capri Adaptive Web Search.
# Does not launch avatar, Ollama, Groq, Tavily or live web services.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $tests = @(
        'test_h39ne1f14b3_adaptive_fast_web.py',
        'test_h39ne1f14b2_web_answer.py',
        'test_h39ne1f14b_capri_web_chat.py',
        'test_h39ne1f14b1_public_weather_intent.py',
        'test_h39ne1f14a_capri_web_policy.py'
    )
    foreach ($name in $tests) {
        Write-Host ""
        Write-Host ("[B.3] Testing " + $name)
        & python -m unittest discover -s tests -p $name -v
        if ($LASTEXITCODE -ne 0) {
            Write-Host ("[B.3] FAILED: " + $name) -ForegroundColor Red
            exit 1
        }
    }
    Write-Host ""
    Write-Host '[B.3] Python syntax checks...'
    $files = @(
        'satou/tools/capri_web_chat_h39ne1f14b.py',
        'satou/tools/capri_web_answer_h39ne1f14b2.py',
        'satou/tools/capri_web_policy_h39ne1f14a.py',
        'satou/voice/engine.py',
        'satou/core/persona.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[B.3] Python syntax check failed.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[B.3] Fast offline regression PASS.' -ForegroundColor Green
    exit 0
} finally {
    Pop-Location
}
