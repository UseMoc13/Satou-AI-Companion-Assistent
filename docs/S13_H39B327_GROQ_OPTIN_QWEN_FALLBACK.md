# H39-B3.27 — Groq opt-in text chat + Qwen3.5 4B local fallback

## Status

This is a deliberately limited, **opt-in terminal-text pilot**, not an unconditional production cloud replacement. Existing voice/avatar, memory/knowledge, tool and screen/camera routes are unchanged. The user previously verified synthetic Groq GPT-OSS 20B requests through Python after fixing User-Agent (838ms for a short synthetic response, not a benchmark of full dialogues).

### Architecture

- Explicit local command `/groq-mode on` activates a new **process-memory-only** cloud session, if `SATOU_GROQ_CHAT_ENABLED=true` and a local `GROQ_API_KEY` exists. `/groq-mode off` clears the session. No model-generated content or voice command can activate it.
- Only typed ordinary terminal chat goes to Groq, after existing local screen-intent handlers, and only when conservative plaintext filters permit. **Anything you type that passes this filter is sent to Groq**. Do not type secrets or other private details; this heuristic does not guarantee full PII detection.
- A public, short Satou/Capri persona is constructed locally. The legacy character profiles, custom styles, local SQLite memory, actual previous Assistant history, screenshots, camera frames, tool outputs, file contents and other local metadata are never passed to this cloud provider.
- Continuity: at most two prior cloud-consented turns (up to four messages) retained in *process memory only*. The normal persistent conversational memory is not updated by this new route. Session status reports only a count and failure category.
- Groq: fixed official HTTPS endpoint, `openai/gpt-oss-20b`, reasoning effort low, text only, no tool calls, non-streaming; one HTTP request per turn.
- If cloud refuses a turn for privacy, it is handled by local Qwen immediately without touching Groq. On Groq 429, network failure, 5xx, or authentication/model errors, the same typed turn gets one Qwen3.5 4B fallback reply via the existing local Ollama instance at port 11434. There is no automatic cloud retry: 429 sets a 60-second cooldown, other Groq failures set 30 seconds. Failed turns are not replayed to Groq.
- **No Gemma load.** Never start the CPU-only 11435 service for these tests.
- Cloud and local dual-mode state are mutually exclusive; first `/dual-mode off` if necessary.

## Test instructions (PowerShell)

~~~powershell
git fetch origin
git switch feature/s13-h39b327-groq-opt-in-qwen-fallback
git pull --ff-only origin feature/s13-h39b327-groq-opt-in-qwen-fallback
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Ensure normal Ollama 11434 is running and the local model `qwen3.5:4b-q4_K_M` is installed. Your Groq key must be set in your own PowerShell session; never paste it into chat, code, logs or GitHub. You may set it through a hidden `Read-Host -AsSecureString` prompt as previously done.

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_PROFILE="true"
# Do not enable --dual-start-mode: it uses the legacy two-local-model experiment.
python main.py --character satou
~~~

Then type manually:

~~~text
/groq-mode status
/groq-mode on
Halo, apa kabar?
Aku ingin ngobrol tentang game.
/groq-mode status
/groq-mode off
/exit
~~~

Run Capri in a separate session with `python main.py --character capri` and repeat these steps. For fallback simulation, the offline unit tests inject HTTP 429 and network failures without making live requests. **Do not deliberately exhaust your real Free tier tokens.** To test real local fallback without contacting Groq, in an active Groq session type a privacy-blocked prompt such as `Apa itu screenshot?`: it should be routed `qwen-local-privacy` without uploading that text.

## Limitations / safety requirements

- This pilot is **text CLI only**, no streaming or STT/TTS/GUI integration yet.
- No device access permissions are granted and normal `/screen`, `/tool`, `/research`, `/read`, etc. retain their existing permission gates. The cloud provider never receives tool schemas, file contents, camera frames or screenshots.
- Fallback is intentionally stateless with regard to legacy memory; it sends only the current typed turn and a public persona to the local Qwen model. Cloud-only recent history is cleared after a Groq failure. A user may notice reduced conversational continuity during fallback.
- Privacy blocking is heuristic, not a complete PII filter. For genuinely private topics, use `/groq-mode off` and the local Qwen route; do not rely on auto-detection alone.
- Existing `!local`, `!fast` and `!cloud` manual overrides bypass this new experimental route and retain their old behavior; use cautiously.
- Cloud answers and local Qwen fallback answers in this pilot are not persisted to local memory, which is intentionally different from legacy behavior.
- No claim of production readiness until Windows tests and live user review succeed. The old Groq synthetic preview scripts remain available and unchanged.

## Rollback

Type `/groq-mode off` or unset `SATOU_GROQ_CHAT_ENABLED`; the former wipes the experimental in-memory cloud conversation. Old `python main.py` behavior remains unchanged with the flag off.
