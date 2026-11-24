# H39-B3.22 — Dual-Model Readiness (non-production)

## Decision

- Assistant: `qwen3.5:4b-q4_K_M` on the existing Ollama server, loopback port 11434 (CPU/GPU as configured).
- Companion: `gemma4:e4b-it-q4_K_M` on the separately started Ollama CPU-only server, loopback port 11435.
- Ministral is not automatically routed. No model-driven mode switching is enabled.
- Model inference is NOT used to authorize or execute tools.

This change only provides an **offline-default, read-only diagnostics** step. It does not wire chat routing, mutate system settings, claim dual-model readiness, run Ollama models or modify production behavior. The H39-B3.20 `/mode-preview` remains only an in-memory preview.

## Local Windows commands

Open PowerShell terminal 1 for Ollama CPU-only:

~~~powershell
$env:OLLAMA_HOST="127.0.0.1:11435"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:OLLAMA_LLM_LIBRARY="cpu"
$env:OLLAMA_MAX_LOADED_MODELS="1"
$env:OLLAMA_NUM_PARALLEL="1"
ollama serve
~~~

Keep server running; it will wait for requests. The Ollama desktop/main server is expected at 11434. Check each server with `Invoke-RestMethod http://127.0.0.1:11434/api/tags` and `Invoke-RestMethod http://127.0.0.1:11435/api/tags` from terminal 2.

~~~powershell
git fetch origin
git switch feature/s13-h39b322-dual-model-readiness
git pull --ff-only origin feature/s13-h39b322-dual-model-readiness
python -m unittest discover -s tests -p "test_h39b322*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v

# Default preview contacts no Ollama endpoint:
python -m scripts.check_dual_model_readiness_h39

# Explicit read-only status of BOTH local services:
python -m scripts.check_dual_model_readiness_h39 --live-local
~~~

The status probes use only `GET /api/tags` and `GET /api/ps`; they do not run inference, load/unload models or switch roles. `loaded=false` is normal if Ollama has expired a model keep-alive. Ollama's `/api/ps` may omit PROCESSOR; `unknown` does **not** prove CPU-only. Verify Gemma's profile with `$env:OLLAMA_HOST="127.0.0.1:11435"; ollama ps` while it is loaded, then clear the environment variable.

## Quality and follow-up

Previous observed benchmark evidence: Qwen had 16/20 next-tool choices and 2.53 s median on CPU/GPU; Gemma had 18/20 next-tool choices and 6.93 s median CPU-only. Both had weaknesses: a hypothetical request could cause a spurious `open_app`; strict argument matching and generic permissions are not trustworthy production quality assessments. Gemma performed better on the sampled Companion dialogue but its CPU latency requires an end-to-end voice benchmark.

Next stage requires: distinguish explicit interaction mode from temporary Assistant tasks, verified event origin and receipt identity, compare model result with real Permission Gateway policy, capture full synthetic JSON diagnostic (not users' private data), measure two simultaneous instances' RAM and voice TTFA, and run regression tests before any opt-in production routing.
