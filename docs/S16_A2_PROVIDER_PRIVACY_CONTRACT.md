# S16 A2 — Offline provider-routing and privacy-origin contract

**Date:** 2026-11-26  
**Branch:** `feature/s16-a2-provider-privacy-contract`  
**Parent:** `feature/s15-c6-13-dock-seat-overlay-precedence`  
**Status:** implemented as **offline, disconnected policy and diagnostics**. Owner Python QA pending; no production cloud integration.

## Acceptance from owner

Owner considers the latest C6.13 seated Capri foreground and voice-confirmation menu overlay safe. Record this as an owner **visual checkpoint**, not evidence of .NET build/smoke passing (no logs supplied). S15 C6.12 real Supertonic cache measured first MISS **14.75 seconds** and subsequent HIT **3.42 seconds**, with nine cache and six confirmation regression tests passing in the previously supplied terminal output. Preserve all S15 features.

## Target architecture (future)

- **Satou Assistant:** local Ollama `qwen3.5:4b-q4_K_M`, controls local tools strictly under existing permissions.
- **Capri Companion:** Groq cloud via separate consent and privacy boundary, falling back to local Qwen on hard failures/quota. Existing H39 synthetic-only guard remains in force until a separately reviewed consent pathway exists.
- **Current runtime remains unchanged:** legacy `gemma3:4b` stays in production until the future opt-in migration. Old H39 dual-local Gemma/Qwen experiment is *not* S16.

## Scope implemented in S16 A2

- `satou/core/provider_privacy_contract_s16.py`: frozen request/decision types, a strict origin enum, and a pure `decide` function. Satou always routes to **LOCAL_QWEN** as an intended contract; Capri routes to LOCAL_QWEN for *all real inputs*: typed terminal, typed desktop, microphone, screen, camera, files, memory, tools and model outputs. Synthetic Capri request can select CLOUD_GROQ **only** for the exact existing `cloud_privacy_gateway_h39.FIXTURE`, explicitly consented and passed with `synthetic_preview=True`. This does **not** send HTTP requests or invoke providers.
- `synthetic_preview_messages`: builds only the exact preapproved synthetic fixture and a static system prompt from the existing H39 builder. No session history, local knowledge, memory, files, secrets or audio.
- `satou/cli.py`: user-typed `/s16-route-audit` shows a fixed status summary; never exposes tokens, queries, user content or keys, never enables routing.
- `tests/test_s16_a2_provider_privacy_contract.py`: seven offline tests covering local-only Satou, every real Capri origin, dual opt-in, arbitrary/personal text refusal, exact synthetic payload, frozen metadata, constant status and no-network isolation.

**Important:** `LOCAL_QWEN` is a **target policy label**, not proof that Qwen currently handles user chat. S16 A2 does not alter `Assistant.reply`, `VoiceEngine`, chat widgets, character switching, Groq toggles, tool permissions or .env. Without a separately accepted runtime adapter the active Gemma/Ollama path stays unchanged. Future S16 A3 must implement bounded failure/cooldown behavior and ensure private fallback never uploads content. Future A4 must connect opted-in, tested routing to desktop.

## Windows test commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a2-provider-privacy-contract

python -m unittest discover -s tests -p "test_s16_a2_provider_privacy_contract.py" -v
python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v
python -m unittest discover -s tests -p "test_s15_c6_12_confirmation_audio_cache.py" -v
python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v

python main.py --character satou
```

In Satou's typed terminal, enter `/s16-route-audit` and `/s16-readiness`. Expected: A2 reports **not connected to runtime**; A1 still reports **BELUM SIAP**. It must not contact Groq, change models, or read private files. Repeat Capri voice/avatar startup and C6.13 hover/dock QA only if necessary, because this stage does not modify UI or audio code.

## Safe rollback and local files

The owner has untracked backup `.env` variants, audio manifests, experimental logs/scripts, personal files, and local benchmark artifacts. Never run `git clean`, destructive reset or stage all files. New S16 A2 files can be rolled back by switching to the unchanged C6.13 branch after inspecting working tree status. No token, secret, model cache, or audio cache files belong in commits.

**QA boundary:** GitHub commits alone do not confirm Windows unit tests, runtime interactions, .NET build or UI acceptance.
