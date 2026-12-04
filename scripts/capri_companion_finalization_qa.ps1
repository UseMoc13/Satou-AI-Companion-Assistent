# Selected synthetic regression suites; no live API or personal memory tests.
$ErrorActionPreference = 'Stop'
Push-Location (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
try {
    $patterns = @(
        'test_companion_finalization_context.py',
        'test_h39c1_companion_concise_context.py',
        'test_h39c2_companion_dialogue_focus.py',
        'test_h39b327_groq_optin_fallback.py',
        'test_h39b327a_groq_local_mode_polish.py',
        'test_h39b327e_personality_ab.py',
        'test_h39ne1c_dialogue_tones.py',
        'test_h39ne1f3_capri_emotional_voice.py',
        'test_h39ne1f4_natural_voice_conversation.py',
        'test_h39ne1f5_contextual_technical_personality.py',
        'test_h39c3a_local_memory_fact_validation.py',
        'test_h39c3b_memory_correction_review.py',
        'test_h39c3c_readonly_memory_audit.py',
        'test_capri_avatar_command_ace*.py',
        'test_ciae_action_audio.py',
        'test_capri_living_conversation.py',
        'test_capri_dialogue_bank.py',
        'test_aie_headpat_audio.py',
        'test_s15_c6_12_confirmation_audio_cache.py'
    )
    foreach ($pattern in $patterns) {
        Write-Host "[Companion QA] $pattern"
        & python -m unittest discover -s tests -p $pattern -v
        if ($LASTEXITCODE -ne 0) { exit 1 }
    }
    & dotnet run --project apps/satou-aie-policy-smoke/Satou.AiePolicy.Smoke.csproj --configuration Release
    if ($LASTEXITCODE -ne 0) { exit 1 }
    & dotnet build apps/satou-desktop/Satou.Desktop.csproj
    if ($LASTEXITCODE -ne 0) { exit 1 }
    Write-Host '[Companion QA] selected integration and desktop build PASS.'
} finally { Pop-Location }
