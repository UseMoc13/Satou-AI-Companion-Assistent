# S16 A9 — Local Qwen persona quality & manual runtime audit

**Date:** 2026-11-26  
**Branch:** `feature/s16-a9-local-qwen-persona-qa`  
**Parent:** `feature/s16-a8-manual-cli-qwen-route`  
**Status:** committed; Windows Python and live persona QA pending.

## Owner S16 A8 acceptance

Owner Windows PowerShell log confirmed **12/12 A8 tests** and **80/80 S16 A1–A8 tests**, `/s16-chat on` routing normal Satou CLI prose to Qwen, identity answering as Satou, `/screen status` correctly blocked while manual mode is enabled, and `/s16-chat off` clearing session and deactivating Qwen routing. Production startup remained `gemma3:4b`. The Qwen response about Python was relevant but appended an unsolicited follow-up question. Previous A7.1 feedback also noted unnecessary repeated Qwen self-reference during unrelated explanations. These are **persona/style issues**, not routing failures.

## Implementation

- Updated the **local sandbox's fixed Satou system prompt**: respond to the current subject, avoid unrequested mentions of the underlying Qwen/Ollama provider, don't automatically offer help or end in questions, but **continue to disclose the local model honestly when explicitly asked**. This prompt is only used for A7 sandbox and A8 manually opted-in Qwen; it does not modify the production Gemma character behavior.
- Added `satou/core/qwen_persona_quality_s16.py`: pure `review_turn(user_text, answer)` with **four heuristic, advisory categories**: `unprompted_model_mention`, `unsolicited_followup`, `repeated_phrase`, and `unsupported_action_claim`. These are **approximate text-pattern indicators**, not proof of a mistake, not a classifier of private data, and not authorization decisions. The analysis runs locally only after successfully completed A8 Qwen turns.
- `QualityTally` retains **counts only in RAM**, capped at 10,000; the audit never stores raw user prompts, reply text, sample excerpts, API keys or model histories. A8 chat maintains its pre-existing separate bounded three-pair in-memory history, unchanged. The tally is a *different*, aggregate in-memory object. An unsuccessful Qwen reply does not increment quality counts.
- New `/s16-chat qa` is allowed even while manual Qwen mode is active and prints only four aggregate counters and total turns. It makes **no network request** and no model inference. `/s16-chat off` clears both the A8 conversation and A9 counters. Resetting via `on` after a prior off starts a new sample. When conflict shuts down A8, quality counters are also cleared.
- 12 offline mock tests added at `tests/test_s16_a9_qwen_persona_quality.py`, covering each signal, explicit provider disclosure, counting privacy, guard-aware read-only QA command, failures, reset, and prompt scope.
- Existing A1–A8 regression, routing boundaries and no-key cloud posture remain unchanged. `Assistant.reply`, WinForms Chat/All Chat, Capri avatar/dock, Supertonic, microphone, memory, tools and `.env` are untouched. **Groq is not activated.**

## Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a9-local-qwen-persona-qa

python -m unittest discover -s tests -p "test_s16_a9_qwen_persona_quality.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
python main.py --character satou
```

Expected **12 A9 tests**, **92 combined A1–A9 tests** (80+12).

Terminal manual acceptance:

```text
/s16-chat status
/s16-chat qa
/s16-chat on
Apa manfaat mempelajari Python?
/s16-chat qa
Kamu memakai model AI apa?
/s16-chat qa
/s16-chat off
/s16-chat qa
/s16-chat status
```

Expected:
- Initial `qa` shows 0 turns, no Ollama generation.
- A successful normal Qwen answer increments turn count; the offline quality counters may show 0 or more. **A counter of zero does not prove perfection.**
- Model disclosure question should be answered honestly; model mention after this direct question should not be counted as `unprompted_model_mention`.
- `off` empties the ephemeral A8 history and all A9 quality counters; after off, `qa` reports zero.
- Legacy Gemma remains the production default; no automatic tools, no Groq requests, no changes to persisted user memory.

The user's previous real Qwen A6 one-shot response took **17.94 seconds**; A9 does not promise a latency improvement and has no new GPU monitoring or real provider performance measurements. Evaluate real answer naturalness manually from the terminal results.

## Scope/rollback

Preserve the owner's untracked `.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, local audio manifests, workspace files, scripts and scratch files. Do not run destructive cleanup or indiscriminate staging. The prior A8 branch is preserved. If an A9 behavioral regression is detected, stop the manual route with `/s16-chat off` and switch branches after inspecting Git status. No Windows tests were run via the GitHub editing session; owner QA is pending.

## Next gate

**S16 A10** should only consider an opt-in, isolated local-Qwen bridge to the actual desktop Chat UI after the A9 live evaluation and an explicit audit of where the C# UI passes messages to Python, provenance tagging, memory writes, tool calls, cancellation and per-turn rollback. The original architectural target (Satou Qwen locally, Capri Groq with local fallback) remains a future goal; H39 synthetic-only cloud privacy gate is still active.
