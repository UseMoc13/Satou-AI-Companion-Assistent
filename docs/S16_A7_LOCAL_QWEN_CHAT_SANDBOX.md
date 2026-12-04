# S16 A7 — Opt-in isolated local Qwen Chat Sandbox

**Date:** 2026-11-26  
**Branch:** `feature/s16-a7-local-qwen-chat-sandbox`  
**Parent:** `feature/s16-a6-qwen-local-inference-validation`  
**Status:** implemented on GitHub, **owner Windows QA pending**. Not production dual-mode.

## Owner S16 A6 acceptance

PowerShell log on A6 branch: **10/10 A6 tests** passed, **52/52 combined A1–A6** passed. Explicit `/s16-local-check` returned `ready`; `/s16-local-inference` returned `ready | respons diterima: ya | durasi: 17.94s` through local Qwen. `/s16-readiness` still said production **BELUM SIAP**, six blockers; `gemma3:4b` remains production. Groq API key absent. No live GPU temperatures, memory allocation, or end-to-end Desktop/.NET QA were recorded.

## S16 A7 behavior

New `satou/core/local_qwen_chat_sandbox_s16.py` and typed CLI commands:
- `/s16-qwen status` — print safe active/off plus number of RAM conversation pairs; does not initialize model.
- `/s16-qwen on` — explicitly check exact local Ollama model via S16 A5 `/api/tags`. No model generation until a separate `say`.
- `/s16-qwen say Halo` — invoke only Qwen `qwen3.5:4b-q4_K_M` on `http://127.0.0.1:11434`, through existing `Ollama.chat`. Fixed local system prompt, max 450-character user input, ctx 2048, max 128 output tokens, timeout 55s and keep_alive 30m. Bounded assistant output (1200 chars). Session keeps at most **3 successful user/assistant pairs in RAM** and never attaches stored Assistant history, memory, files, tool results, screen, camera or voice transcripts. Raw commands or tool invocation strings beginning with / or ! are rejected in sandbox input; output is **text only**, never parsed as commands or tool permissions.
- `/s16-qwen off` — immediately clears the sandbox's RAM-only conversation and endpoint state; ordinary Chat/Voice/Gemma routing never changed. Closing the process also discards state.
- Invalid input and provider failure return short safe status labels; errors cannot dump private file paths or server responses. Failed turns do not enter the sandbox's context. No automatic retries or cloud fallback.

**No API key required; no Groq network use.** This is an explicitly typed terminal-only sandbox. It does not modify `Assistant.reply`, its history, Gemini/Gemma default, role policy, memory extraction, UI, avatar physics, voice, Supertonic, audio cache or tools. Do not treat an S16 A7 success as a production routing approval or permit model output to trigger system actions.

## User Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a7-local-qwen-chat-sandbox

python -m unittest discover -s tests -p "test_s16_a7_local_qwen_chat_sandbox.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
python main.py --character satou
```

Expected new tests **12/12**, combined A1–A7 **64/64** (7+7+9+9+10+10+12).

Within the Satou typed terminal:

```text
/s16-qwen status
/s16-qwen on
/s16-qwen say Halo, siapa kamu?
/s16-qwen say Jelaskan singkat apa itu Python.
/s16-qwen status
/s16-qwen off
/s16-qwen status
/s16-readiness
```

Expected: initial `nonaktif`; `on` -> `active`; `say` prints local generated answers with `[Qwen Sandbox]`; `status` counts RAM pairs; `off` clears state; `/s16-readiness` continues reporting **BELUM SIAP** since default chat still Gemma. Verify there are no unrelated tool permission prompts or cloud requests, and original Chat/Voice remains stable. Qwen inference can load CPU/GPU and take time (A6 measured 17.94s for its one-shot synthetic probe); no temperature or latency claims are made for A7 until owner measures.

## Data/rollback

Previous A6 branch remains intact. Preserve owner's untracked `.env.backup`, `.env.backup-before-settings-fix`, benchmarks, audio manifests, scripts and scratch files. Never use `git clean`, destructive resets or indiscriminate `git add -A`. No GitHub commit contains API keys or private chat data. Terminate the sandbox with `/s16-qwen off` when done. **Do not activate or configure Groq for this stage.**

## Next stage

S16 A8 may add opt-in local Qwen routing to a controlled part of Satou's main chat after independent safety/regression acceptance. Production voice, Capri automatic cloud routing, memory/tools and UI remain behind separate explicit gates and privacy review.
