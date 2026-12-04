# H39-B3.25 — Character-aware dual-model voice startup (experimental)

## Scope

This stage extends H39-B3.24 (opt-in dual local chat) to allow an **explicit startup mode for both terminal and voice**. It does not add GUI mode buttons, automatic mode recognition, voice command switching, screen/tool authorization, new memory storage, or new voice models. The `VoiceEngine` already delegates to `Assistant.reply` / `Assistant.reply_stream`; this release selects initial state before constructing the engine.

Roles:
- Assistant: Qwen3.5 4B at normal Ollama 11434.
- Companion: Gemma4 E4B at independent CPU-only Ollama 11435.

Use `--character satou` or `--character capri` so that the **existing managed character profile** and existing per-character memory context can be selected. Previous unqualified `python main.py` logs had `character=` blank, which did not test actual character management. Character prompts remain sourced from the existing `configure_character`, `Assistant._system_prompt`, and `personality_runtime` modules. Switching the model does not change character identity, voice preset or memory ownership.

### Commands (Windows PowerShell)

Run CPU-only Gemma server in its own PowerShell terminal:

~~~powershell
$env:OLLAMA_HOST="127.0.0.1:11435"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:OLLAMA_LLM_LIBRARY="cpu"
$env:OLLAMA_NUM_PARALLEL="1"
$env:OLLAMA_MAX_LOADED_MODELS="1"
ollama serve
~~~

Then use another PowerShell terminal in the repo:

~~~powershell
git fetch origin
git switch feature/s13-h39b325-character-voice-dual-start
git pull --ff-only origin feature/s13-h39b325-character-voice-dual-start

python -m unittest discover -s tests -p "test_h39b325*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m scripts.check_dual_model_readiness_h39 --live-local

$env:SATOU_DUAL_MODEL_CHAT_ENABLED="true"
$env:SATOU_PERSONALITY_RUNTIME="experiment"
$env:SATOU_PROFILE="true"

# Text managed character: opt-in active from startup
python main.py --character satou --dual-start-mode companion

# Optionally voice (same explicit startup, no speech mode changes)
python main.py --character satou --dual-start-mode companion --voice

# For second character, if desired:
python main.py --character capri --dual-start-mode companion
~~~

If your usual voice startup uses a character picker, you can combine `--choose-character` and `--dual-start-mode companion` (but not `--character` and `--choose-character` together).

The command-line startup option **requires** the `SATOU_DUAL_MODEL_CHAT_ENABLED=true` flag, otherwise it fails closed. Voice mode cannot use the terminal `/dual-mode` command unless a future trusted UI control is added. The selected mode is session-scoped, not saved across restarts.

### Manual verification

In text mode:
1. Ask `Siapa namamu?` and verify correct managed character; the existing direct identity reply may bypass the LLM, which is expected.
2. Discuss a short project, then ask a context question.
3. `/dual-help Jelaskan apa itu traceback Python.` while in Companion; inspect that mode remains Companion and that Qwen is selected (profile logs).
4. `/dual-mode assistant` and ask a technical question; `/dual-mode companion` to return; re-check identity.
5. `/dual-mode off` to stop routing immediately.

In voice mode, test with F9/F8/F7 workflow as configured. Verify voice STT and synthesis still work and that the model remains Gemma for normal Companion turns. Voice mode changes are **not** inferred from speech.

For voice performance, use profile logs together with a clock or recording to capture total STT latency, model load time / first token, TTS first audio and end-to-end perceived delay; the existing logs do not establish simultaneous CPU/RAM headroom or guarantee the two models stay resident. Verify with Windows Task Manager and the two `ollama ps` servers. CPU-only Gemma might contend with Whisper/STT and Supertonic TTS.

### Guardrails and limitations

- All changes are opt-in. Text-only and voice startup share the existing `Assistant` class and the same character settings.
- No permission gateway changes, no autonomous tools, no tool execution from spoken/model text, no background agent.
- `SATOU_PERSONALITY_RUNTIME=experiment` only changes social response behavior for qualifying social turns and managed characters. Technical questions stay on existing assistant prompt; no forced roleplay.
- A normal text-mode `/dual-mode` command can select modes; no avatar button or speech-driven mode switching yet.
- The tests are local unit tests with synthetic/mocked state, not live voice verification. **Do not claim production readiness until Windows voice tests pass.**
- Real character-memory context may contain private information. Avoid pasting full personal logs publicly; share sanitized route/performance diagnostics instead.
