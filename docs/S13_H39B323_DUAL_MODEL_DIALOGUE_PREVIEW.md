# H39-B3.23 — Dual-model dialogue preview (isolated; opt-in)

This stage is a real **synthetic local inference preview** of two fixed Ollama endpoints, not a production model router.

- Companion: `gemma4:e4b-it-q4_K_M` at `127.0.0.1:11435` (launch separately CPU-only).
- Assistant: `qwen3.5:4b-q4_K_M` at `127.0.0.1:11434` (desktop Ollama CPU/GPU).
- The shared character identity is Satou; changing the backend model is not changing the character.
- H39-B3.19 state machine is used only for trusted, explicit **synthetic UI** mode choices.
- One temporary, explicitly scripted Assistant help request returns through the Assistant endpoint while the persistent Companion mode stays Companion.
- The synthetic conversational history follows the same scenario across endpoints, bounded to the latest 10 messages.
- No real chat history, user memory, browser, screen, files, settings, tool calls, actual receipts, background work, or production routing is accessed or modified. Assistant suggestions are **text-only**.

## Windows steps

Start the dedicated Gemma Ollama CPU-only service **in its own PowerShell**:

~~~powershell
$env:OLLAMA_HOST="127.0.0.1:11435"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:OLLAMA_LLM_LIBRARY="cpu"
$env:OLLAMA_MAX_LOADED_MODELS="1"
$env:OLLAMA_NUM_PARALLEL="1"
ollama serve
~~~

Leave this terminal running. The normal Ollama desktop service stays at 11434.

From a **second** terminal in the repository:

~~~powershell
git fetch origin
git switch feature/s13-h39b323-dual-model-dialogue-preview
git pull --ff-only origin feature/s13-h39b323-dual-model-dialogue-preview

python -m unittest discover -s tests -p "test_h39b323*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

# No Ollama requests:
python -m scripts.preview_dual_model_dialogue_h39

# Explicit opt-in: 8 connected synthetic turns, both Ollama endpoints
python -m scripts.preview_dual_model_dialogue_h39 --live-local

# Shorter smoke test if needed:
python -m scripts.preview_dual_model_dialogue_h39 --live-local --limit-turns 4
~~~

Compare output across **eight** prompts: first two Companion; third is a temporary text-only Assistant help request; fourth returns to Companion without permanent switching; fifth manually selects Assistant; sixth remains Assistant; seventh manually selects Companion; eighth checks continuity. The CLI prints model, role, persistent mode and latency per turn.

## Review requirements

Record real per-turn latency (especially Gemma on CPU), whether the model remembers 'proyek Python' after backend switching, whether the temporary technical help changed the saved mode (it must not), whether identity stays Satou, and whether either model falsely claims having run software or accessed the screen. The tool/permission gateway is **not connected**. Results do not establish safety for autonomous tool execution.

When testing two active services, monitor `ollama ps` for each host and Windows Task Manager for RAM/VRAM. This preview uses `keep_alive="30s"` to reduce resource retention but it can temporarily load both models in separate server processes. Stop on excessive memory pressure or thermal issues.

## Follow-up before production enablement

1. Audit production tool policy and trusted event origins; the H39-B3.19 `source` string is illustrative and not a security authentication boundary.
2. Add a separately guarded, opt-in adapter that changes provider routing for normal conversation only after end-to-end regressions, not based on model self-proposed mode.
3. Preserve character-specific system prompts and validated memory provenance. Do not promote synthetic history directly into personal memory.
4. Measure voice STT → first LLM tokens → first TTS audio and full turn duration with both local servers.
