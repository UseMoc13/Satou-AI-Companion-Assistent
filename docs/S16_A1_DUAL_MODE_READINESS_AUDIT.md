# S16 A1 — Dual-Mode Readiness Audit (read-only)

**Branch:** feature/s16-a1-dual-mode-readiness-audit
**Parent:** feature/s15-c6-9-capri-front-of-dock-settings
**Date:** 2026-11-26
**Status:** implemented and committed; native Windows/python testing pending. Production routing unchanged.

## Goal
Preserve the owner's accepted S15 visual, UI, voice, avatar and Settings baseline while preparing a future dual-mode integration: Satou = local Ollama Qwen3.5 4B, Capri = consent-bounded cloud Groq, with explicit local Qwen fallback on quota/hard failure. Do NOT silently reactivate the former dual-local Gemma + Qwen experiment.

## Audit findings
- Current Settings default SATOU_MODEL_CHAT is gemma3:4b; the user explicitly said the current running model was still legacy and the provider change was deferred until after Mic work.
- Existing H39 dual_model_chat_runtime_h39.py targets TWO local Ollama endpoints; not the agreed cloud/local production routing.
- Existing Groq preview is terminal-only and opt-in. The fixed synthetic-only H39 cloud guard is intentionally too restrictive to authorize arbitrary real conversation, memories, screen, files, camera or tool data. It must not be bypassed to rush S16.
- S15 C6.8.3 review bubble and Quick Input correction are owner visually accepted. C6.9 Always On Top code is committed but user has not provided Windows acceptance yet.

## Changes
- satou/core/dual_mode_readiness_s16.py: pure local immutable readiness snapshot and safe text report. Flags mismatched local target model, old dual-local experiment, Groq preview state, key availability (boolean only), experimental Mic, and the three mandatory production blockers (desktop integration, privacy boundary, fallback/rollback). Always reports not production-ready until future separately accepted implementation.
- satou/cli.py: explicit /s16-readiness (trusted typed terminal entry) and help text. Does not modify existing dispatch, provider clients, character mode, TTS, STT, consent, routing or settings. The only key access is bool(GROQ_API_KEY present); no secret value is printed.
- tests/test_s16_a1_dual_mode_readiness.py: seven fully offline checks on immutability, target mismatch, old dual-local state, manual Mic baseline, privacy-safe logging, no provider activation, invalid characters.

## Owner validation on Windows
```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a1-dual-mode-readiness-audit
python -m unittest discover -s tests -p 'test_s16_a1_dual_mode_readiness.py' -v
python -m unittest discover -s tests -p 'test_s15_c6_8_voice_confirmation_popup.py' -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```
Type /s16-readiness in the terminal. It must not activate Groq, change currently running model, reveal key values or show a production-ready verdict. Verify Capri's accepted bubble, four-button confirmation, composer, Mic default and C6.9 foreground behavior remain intact.

## Next acceptance gate
Only after the owner's approval, implement opt-in cloud/local router on a separate S16 branch with explicit provenance classification, separate local tools, consent and safe fallback. Real conversation must NEVER be inferred synthetic solely by rewriting/redacting it; no screen/camera/file/memory/tool context to Groq. Do not claim this readiness stage is a complete integration.

**Rollback:** switch to feature/s15-c6-9-capri-front-of-dock-settings after checking local status; preserve .env, private datasets, custom JSON/voice/avatar files and untracked work.