# S16 A6 — Single-shot local Qwen inference validation

**Date:** 2026-11-26  
**Branch:** `feature/s16-a6-qwen-local-inference-validation`  
**Parent:** `feature/s16-a5-local-qwen-health-probe`  
**Status:** Implemented and committed; Windows QA **pending**.

## Owner A5 acceptance

Owner shared Windows PowerShell log on A5 showing **10/10 S16 A5 tests**, **42/42 combined A1–A5 tests**, and `/s16-local-check` returning **`ready | Qwen target tersedia: ya`**. Startup remained `gemma3:4b`. This confirms the **exact model tag is installed**, not that inference or GPU capacity has been tested. No Groq API key is installed or needed here. Preserve the user's untracked .env backups, benchmarks, workspace files, and manifests.

## Scope

`satou/core/local_qwen_inference_s16.py` adds `run_local_inference`: a deliberate **one-shot** local Qwen probe, *never* called on import or from ordinary conversation. It first checks `/api/tags` through S16 A5, then makes at most one local Ollama `/api/chat` call to `qwen3.5:4b-q4_K_M` with fixed synthetic Indonesian text `Jawab hanya dengan kata SIAP.`, context 2048 and 32 output tokens, local request timeout 35 seconds, keep-alive 30m. It does not read or send conversation history, files, screens, memory or tools, cannot call Groq, and **does not switch** `Assistant.reply` or the default `gemma3:4b`.

`/s16-local-inference` is the sole CLI entry; it must be typed explicitly, and prints only a bounded status and elapsed seconds, not raw model output. Ten unit tests use fake local model-list and chat callbacks, exercising exact synthetic prompt, invalid endpoints, no model, server failure, timeout and output privacy. No live network testing is claimed in GitHub editing environment.

**Important distinction:** Unlike A5, **A6 actually loads/runs Qwen**, potentially allocating CPU/GPU RAM and heating the laptop. Monitor hardware temperature externally if desired; no measurements are invented or automatically recorded. Ollama `keep_alive=30m` may retain model after the one response. If temperature or performance is problematic, stop using the new command and return to legacy chat; there is no automatic production model migration.

## Owner test on Windows

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a6-qwen-local-inference-validation

python -m unittest discover -s tests -p "test_s16_a6_local_qwen_inference.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v

python main.py --character satou
```

Inside Satou CLI:
```text
/s16-local-check
/s16-local-inference
/s16-readiness
```

Expected A6 unit tests: **10/10**. Expected combined A1–A6: **52 tests** (7 + 7 + 9 + 9 + 10 + 10). The new one-shot command reports `ready` only if Ollama completed a nonempty bounded reply; errors show `model_missing`, `invalid_endpoint`, `unreachable`, `invalid_response`, `generation_failed`, or `empty_response`. The model's actual response **is never displayed** because this is an operational health check, not a quality benchmark.

If testing resource utilization, you may optionally inspect `nvidia-smi` on the Windows host before/after the command. Model/driver temperatures and memory allocation must come from owner evidence, not guesses. No API key or change to `.env` is required.

## Follow-up gate

After owner provides A6 logs and accepts speed/temperature, consider S16 A7 **explicit local Qwen chat sandbox** (still manual opt-in) using a dedicated in-memory conversation, without turning on automatic dual-mode or Groq cloud for personal text. Any transition to main chat/voice must have separate privacy, role, rollback and regression acceptance.

## Rollback

The parent A5 branch stays intact; stage neither untracked private files nor .env. Do not use `git clean` or `git reset --hard`. No GUI code, avatar physics, dock placement, voice engine, Supertonic or cached WAV was modified here.
