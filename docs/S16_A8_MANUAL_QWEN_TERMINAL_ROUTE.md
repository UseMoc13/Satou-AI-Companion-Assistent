# S16 A8 — Manual Qwen route for ordinary typed Satou CLI (opt-in)

**Date:** 2026-11-26  
**Branch:** `feature/s16-a8-manual-cli-qwen-route`  
**Parent:** `feature/s16-a7-1-qwen-satou-identity-guard`  
**Status:** code committed, owner Windows QA pending.

## Owner A7.1 checkpoint

Owner Windows terminal evidence: **16/16 A7.1 tests passed**, **68/68 combined A1–A7 S16 tests passed**. Direct identity `Halo, siapa kamu?` returned Satou; explicit technology question returned Qwen; three sandbox message pairs recorded temporarily; `off` cleared memory. A Python explanation mentioned Qwen unnecessarily and contained awkward phrasing; this remains a **persona-quality** issue for later evaluation. Production startup was still `gemma3:4b`; Groq key absent.

## Scope and routing

This A8 change introduces **separate manual opt-in Qwen handling of ordinary typed terminal prose**, without modifying `Assistant.reply`, desktop WinForms Chat/All Chat, avatar/voice, tool or persistent memory mechanisms.

- `/s16-chat status`: reports whether manual Qwen terminal route is enabled; no network.
- `/s16-chat on`: valid only for **Satou character**, without existing Groq or legacy dual-local sessions; checks exact Qwen tag through the previously validated localhost-only Ollama health reader. It never modifies `.env` or production settings, or pulls the model.
- When enabled, ordinary typed non-slash terminal turns are routed to a **separate ephemeral A7-backed Qwen session**, before natural screen/intent, Groq, web suggestion and legacy `Assistant.reply` dispatch. Bounded text, `ctx 2048`, 128 output tokens, up to three RAM-only conversation pairs; direct identity questions use the existing deterministic Satou policy. Outputs are labeled `Satou [qwen-local-manual]`. **Main Assistant history, memory, tools and provider preferences are untouched.**
- While A8 is enabled, unrelated slash commands (including tools, screen, Groq, dual-local, sandbox and help) are blocked with an instruction to turn A8 off first. `/s16-chat off`, `/s16-chat status`, `/quit` and `/exit` remain functional. `!cloud`, `!fast`, `!local` are **blocked**, not silently relayed elsewhere.
- `/s16-chat off`: clears only the A8 RAM-only history; original Gemma/legacy terminal routing is restored for subsequent messages. Failure in Qwen shows a local error status; no fallback to Gemini/Groq/Gemma or permission escalation.
- Older A7 `/s16-qwen` remains a separate isolated sandbox; A8 does not copy its history or use it as memory.
- Tests `tests/test_s16_a8_manual_qwen_terminal_route.py`: 12 pure mocked cases for default off, explicit activation, character conflicts, cloud/dual conflicts, no main Assistant calls, identity, slash/override guards, history reset/rollback, invalid input, safe failure and no-network status.

**Crucial distinction:** This is *typed terminal main-prose path only*. It is not desktop voice, WinForms Chat/All Chat, automatic character switching, tool runtime or Groq cloud production integration. `/s16-readiness` may correctly remain BELUM SIAP because it assesses the later full desktop/cloud rollout.

## Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a8-manual-cli-qwen-route

python -m unittest discover -s tests -p "test_s16_a8_manual_qwen_terminal_route.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
python main.py --character satou
```

Expected: **12 A8 tests and 80 combined S16 tests** (68+12).

In terminal:

```text
/s16-chat status
/s16-chat on
Halo, siapa kamu?
Apa manfaat belajar Python?
/s16-chat status
/screen status
/s16-chat off
/s16-chat status
Halo
/s16-readiness
```

Expected: status starts off; `on` enables local Qwen; ordinary prose shows `[qwen-local-manual]`; while active `/screen status` is explicitly blocked, with no tool execution; `off` clears A8 history and restores legacy route. The final `Halo` after off is intentionally an ordinary production/Gemma turn and **may** trigger legacy memory, depending on settings; use it only if comfortable. No Groq API key is required. Qwen could load CPU/GPU, so monitor the host machine for thermals and memory use if useful.

## Risk / privacy / rollback

This is manual and process-local: no changes to role permissions, `.env`, settings, history persistence or PC tools. Do not delete or stage any owner's untracked files (including `.env.backup`, benchmarks, audio manifests, scripts and other scratch files). Never use destructive reset or `git clean`. If validation fails, exit and switch to the prior `feature/s16-a7-1-qwen-satou-identity-guard` after inspecting local changes. No .NET/visual or real runtime tests were executed through GitHub editing tools; owner acceptance remains pending.

## Future

S16 A9 should assess answer naturalness, latency/thermal measurements, and limited role-aware Qwen integration to desktop UI after independent consent and isolation review. Privacy contract for Groq remains synthetic-only until a separate reviewed pathway is authorized.
