# H39-B3.26 — Groq Provider & Balanced Privacy Preview

## Scope

This is an offline-default, isolated first stage, NOT production routing.

- Proposed main backend: Groq model openai/gpt-oss-20b, Free tier only when accessible to account.
- Proposed fallback (future H39-B3.27): local qwen3.5:4b-q4_K_M, Ollama 127.0.0.1:11434.
- Gemma remains an experimental model, not loaded as a fallback.
- Existing Satou/Capri identity, voice, tools, permissions, SQLite memory, screen and camera are NOT changed.

Privacy is deny-by-default: this preview can send only the exact fixed synthetic question 'Jelaskan dalam satu kalimat mengapa langit tampak biru.' with explicit --live-groq opt-in. No personal dialogue, file, camera, screen, memory, or even unreviewed sanitized summaries can be passed in this stage.

Groq is a third party: live requests transmit the fixed synthetic text over HTTPS. Review privacy settings and Zero Data Retention at https://console.groq.com/settings/data-controls and https://console.groq.com/docs/your-data . ZDR does not mean the request stays on your device.

## Validation in Windows PowerShell

~~~powershell
git fetch origin
git switch feature/s13-h39b326-groq-privacy-preview
git pull --ff-only origin feature/s13-h39b326-groq-privacy-preview
python -m unittest discover -s tests -p "test_h39b326*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
# offline only; never accesses Groq or credentials:
python -m scripts.preview_groq_privacy_h39
~~~

After confirming the fixed synthetic question above is acceptable for cloud transfer, enter your API key ONLY locally, not in GitHub or ChatGPT:

~~~powershell
$env:GROQ_API_KEY = "PASTE_YOUR_KEY_LOCALLY"
python -m scripts.preview_groq_privacy_h39 --live-groq
Remove-Item Env:GROQ_API_KEY
~~~

Live mode makes at most one HTTPS POST to https://api.groq.com/openai/v1/chat/completions using openai/gpt-oss-20b, reasoning_effort=low, max_completion_tokens=192, no tools and no automatic retries. It reports API token usage and request latency. HTTP 429 is reported as rate_limited; 401 and 403 are distinguished, and response error bodies and secrets are never printed.

**No automatic Groq-to-Qwen fallback exists in H39-B3.26.** This will be an independent later stage with cooldown, rate-limit classification, per-turn permission, privacy-aware routing and a no-double-output streaming rule. Explicit human consent for cloud and any separate screen/file/camera uploads remains mandatory.

Passing mock tests does NOT prove live compatibility, thermal benefit, or production readiness. Keep normal application behavior unchanged until the next validated stages.
