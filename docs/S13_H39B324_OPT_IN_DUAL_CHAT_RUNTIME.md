# H39-B3.24 — Opt-in dual-model local chat runtime

**Scope:** cautious integration of the two chosen local Ollama backends into the existing Satou `Assistant.reply()`, `Assistant.reply_stream()`, and privacy-isolated local chat path.

This is **not** an autonomous tool agent, auto mode router, or production-default migration.

| Role | Ollama endpoint | Installed tag |
|---|---|---|
| Companion | `http://127.0.0.1:11435` CPU-only service | `gemma4:e4b-it-q4_K_M` |
| Assistant | `http://127.0.0.1:11434` normal CPU/GPU service | `qwen3.5:4b-q4_K_M` |

### Guardrails

- `SATOU_DUAL_MODEL_CHAT_ENABLED=false` (default) means **all existing behavior stays unchanged**.
- Even when the environment flag is enabled, dual routing starts inactive; the user must explicitly enter `/dual-mode companion` or `/dual-mode assistant` in the text CLI to opt in for that process.
- `/dual-mode off` immediately returns ordinary chat to the original configured model, without touching stored memory or tool rights.
- `/dual-help YOUR QUESTION` runs one text-only temporary assistant turn on Qwen, then restores the current Companion/Assistant mode in a `finally` block. It does not invoke a tool. Avoid including sensitive or privileged information in test messages.
- Existing `!fast` and `!cloud` explicit override routes, explicit slash tools, local web search/knowledge, embedding and image model routes continue to use their prior providers/models; even explicit cloud fallback is not silently intercepted. `!local` remains an explicit routing override rather than ordinary mode-based chat.
- No new tool permissions, camera/screen authorization, model-generated auto switching, background processes, saved mode state, or new persistent memory. Existing memory behavior and character-specific prompts remain under the same existing Assistant code path. This feature does **not** mean models can safely execute tools.
- The CLI command dispatch is the only trusted mode-selection entry in this stage. The H39-B3.19 model-origin `source` string is **not** an authentication mechanism.
- Mode selection is independent of character selection Satou/Capri; this feature does not switch characters or the current persona.
- Mode selection from voice or avatar UI is **not wired** at this stage, although `reply_stream` will use the opt-in selected session mode after manual CLI selection in a supported integrated launcher. Do not imply voice UI can change modes already.

### Local Windows setup

Keep the normal Ollama service at `127.0.0.1:11434`. Start a second PowerShell terminal dedicated to Gemma CPU-only:

~~~powershell
$env:OLLAMA_HOST="127.0.0.1:11435"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:OLLAMA_LLM_LIBRARY="cpu"
$env:OLLAMA_NUM_PARALLEL="1"
$env:OLLAMA_MAX_LOADED_MODELS="1"
ollama serve
~~~

Use another PowerShell terminal in Satou's repository:

~~~powershell
git fetch origin
git switch feature/s13-h39b324-opt-in-dual-chat-runtime
git pull --ff-only origin feature/s13-h39b324-opt-in-dual-chat-runtime

python -m unittest discover -s tests -p "test_h39b324*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m scripts.check_dual_model_readiness_h39 --live-local

# Enabled ONLY in this PowerShell session (do not edit .env yet)
$env:SATOU_DUAL_MODEL_CHAT_ENABLED="true"
python main.py
~~~

### Interactive smoke test

At the `Kamu >` prompt, enter each command/message on its own line:

~~~text
/dual-mode status
/dual-mode companion
Halo Satou, aku sedang mempelajari Python.
Aku ingin ngobrol sebentar.
/dual-help Jelaskan singkat apa itu traceback Python tanpa menjalankan kode.
/dual-mode status
Tadi kita sedang membicarakan bahasa pemrograman apa?
/dual-mode assistant
Jelaskan perbedaan list dan tuple dengan singkat.
/dual-mode companion
Boleh lanjut ngobrol santai?
/dual-mode off
/dual-mode status
/exit
~~~

Expected outcomes: status initially inactive; Companion turns use Gemma CPU-only; `/dual-help` uses Qwen for one turn, without changing mode; manual Assistant uses Qwen; manual Companion returns to Gemma; `off` restores original local chat routing. This CLI intentionally does **not** print model name on every turn, and no agent tool is executed by the dual-mode controls. Inspect both Ollama servers with `ollama ps` using `OLLAMA_HOST` for active model/CPU profile. Existing deterministic direct-response paths can respond without invoking either LLM; this is expected.

### Acceptance and rollback

Only use the dual-mode feature experimentally until Windows test reports and hands-on dialog are verified. If a server is unavailable, the model request should fail visibly instead of silently falling back to the wrong model, cloud or a tool.

To rollback immediately in the CLI: `/dual-mode off`; to disable in future process sessions, clear `$env:SATOU_DUAL_MODEL_CHAT_ENABLED` or set it to `false`. The actual voice/audio first-token latency, simultaneous model RAM consumption and eventual GUI mode controls still require a separate benchmark.

Do not mark H39-B3.24 production-ready based on mock-only tests.
