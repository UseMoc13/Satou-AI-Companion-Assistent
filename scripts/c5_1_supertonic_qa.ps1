# C5.1 deterministic Supertonic playback-start/ESC responsiveness QA.
# Synthetic audio only. Does not open a real mic, camera, pygame mixer,
# Groq, web, avatar or private user memory data.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
    $groups = @(
        'test_c5_1_supertonic_playback_responsiveness.py',
        'test_supertonic_live_s8_3e.py',
        'test_supertonic_latency_s8_3c.py',
        'test_supertonic_audio_s8_3f.py',
        'test_supertonic_speech_s8_3i.py',
        'test_first_audio_s13_d1_4.py',
        'test_c16_g233f_owner_interrupts.py'
    )
    foreach ($group in $groups) {
        Write-Host ''
        Write-Host ('[C5.1] Running synthetic voice QA: ' + $group)
        & python -m unittest discover -s tests -p $group -v
        if ($LASTEXITCODE -ne 0) {
            Write-Host ('[C5.1] FAILED: ' + $group) -ForegroundColor Red
            exit 1
        }
    }
    $files = @(
        'satou/voice/supertonic_audio.py',
        'satou/voice/supertonic_live.py',
        'satou/voice/tts.py',
        'tests/test_c5_1_supertonic_playback_responsiveness.py'
    )
    & python -m py_compile @files
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.1] Python syntax FAILED.' -ForegroundColor Red
        exit 1
    }

    Write-Host '[C5.1] Running accepted C4.3 + gesture/memory/dialogue regressions...'
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c4_3_dock_bubble_qa.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[C5.1] Prior desktop regression FAILED.' -ForegroundColor Red
        exit 1
    }
    Write-Host '[C5.1] Supertonic playback responsiveness and full regressions PASS.' -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
