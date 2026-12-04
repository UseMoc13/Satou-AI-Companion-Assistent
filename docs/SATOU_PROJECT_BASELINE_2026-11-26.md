# Satou AI Assistant & Companion — Project checkpoint / regression guard

**Date:** 2026-11-26 (Asia/Jakarta)  
**Repository:** `UseMoc13/Satou-AI-Companion-Assistent`  
**Documentation baseline:** `feature/s15-c6-7-2-mic-timeout-evidence-audit`  
**Evidence:** `docs/PROJECT_STATUS.md` at that branch and owner discussion through 2026-11-26.  
**Purpose:** documentation-only checkpoint while the owner is testing C6.7.2. This document does not assert Windows QA passed.

## Non-regression agreement

- Do not delete, revert, replace or silently redesign owner-accepted behavior when fixing an unrelated feature.
- The uploaded `satou ai assistant and companion.zip` contains an older September 2026 snapshot; do **not** replace current S13–S15 GitHub files with it.
- Keep patches small and branch from a verified, explicitly chosen checkpoint; inspect upstream head, `docs/PROJECT_STATUS.md`, local `git status --short --branch` and untracked files first.
- Preserve owner-local `.env`, `.env.backup`, `data/`, recordings, datasets, avatar packs and custom preferences/JSON. Avoid destructive `git clean -fd` or `git reset --hard` and do not overwrite untracked content.
- Report separately what is committed, what passes simulated/local checks, what the owner verified on Windows, and what still needs hardware/UI acceptance.

## S15 voice / UI progression and evidence

| Stage | Protected outcome | Verified status |
|---|---|---|
| C5.7 | Accepted Capri Night City bubble: all four tail directions, 10px upper and 8px lower text spacing, 18px attached footer, compact expand tab | Owner accepted visually; protect as frozen styling baseline |
| C6.2.2 | Night City All Chat resize/repaint fix without diagonal traces | Owner stated visual issue resolved |
| C6.3 | Answer/history scroll continuity; Single selection survives eviction | Owner evidence for **C6.3**: .NET build succeeded, desktop smoke **603 checks, 0 failures** |
| C6.4 | Right-aligned KAMU question and left-aligned CAPRI answer in Chat and All Chat | Owner reported working; do not confuse with C6.3 numerical tests |
| C6.5 | GUI Mic uses existing Python VoiceEngine F9 event loop, `voice.control` handshake and small elapsed timer to Mic right | Implemented; safeguard single-recorder bridge and debounce |
| C6.6 | GUI mic auto-stop, answer in Capri bubble, stable moved Chat window location | Implemented; silence behavior later refined |
| C6.7 | Spectral/noise-aware mic detection, 3s silence after speech, 8s no-speech, 20s hard cap | Repeated real-world false 8s discard drove follow-up |
| C6.7.1 | Recovery of speech lost by strict FFT gate | Owner: **37 Python Mic tests passed**, **.NET build succeeded** (preexisting CS0649 warning), **desktop smoke 609/0**; real Mic still incorrectly discarded speech |
| **C6.7.2** | Acoustic activity tracked separately from confident speech; ambiguous recordings take `verify` path through local Whisper with F8 confirmation | **Implemented / committed; new native Windows tests, build, smoke and real microphone QA pending.** Never attribute C6.7.1 results to C6.7.2. |

## C6.7.2 acceptance contract (owner still testing)

1. GUI Mic still uses the **existing** `voice.control` → VoiceEngine owner loop, not a second audio recorder.
2. Quiet/stationary noise can be discarded at approximately **8 seconds without speech**, but genuine continuing acoustic activity must not be destructively discarded at exactly 8 seconds solely because FFT speech confidence is low.
3. After about **3 seconds without activity**, or at the **20-second hard cap**, uncertain audio is checked with **local Whisper VAD**. Any uncertain transcript requires **F8 human confirmation** before a model response or tool action. If confirmation is unavailable/disabled, fail closed.
4. Keep manual F9 flow and F8/F7/ESC confirmation/editor controls, Whisper STT, Supertonic TTS, and Capri answer-bubble behavior intact.
5. Optional `[MicAudit]` must contain aggregate non-content statistics only; do not expose raw audio/transcripts via diagnostics.
6. Manual owner QA: speaking immediately on mic start, quiet speech, continuous speech past 8s, fan/street noise, stationary hiss, 3s quiet auto-submit, 8s truly empty discard, 20s hard stop, manual F9, verification/F8, bubble and Chat/All Chat placement, permission fail-closed behavior.

## Other protected components

- **Capri Night City:** dock and bubble, Chat (composer and recent user/answer pair), All Chat (read-only Single/Semua, paging and history scroll), no jump in window Top during voice state updates. Preserve accepted C5.7 geometry and C6.2.2 resize/repaint.
- **Satou UI:** separate minimal dark design; do not unify or overwrite Capri-specific controls with Satou preferences.
- **Capri avatar:** preserve V6–V7+ gravity, seating, follow/window rules, orientation, blink/glitch, dock/radial controls and native recall/teleport. Some historical avatar acceptance points remain pending; do not mark all as complete without owner tests.
- **Teleport:** the external `form.png` and `disapires.png` integration was cancelled by owner and must **not** be reinstated. Procedural Capri Rift V7.8 and settings V7.8.1 exist but require independent Windows acceptance.
- **Models / privacy:** Companion Capri through cloud Groq with synthetic-text-only boundary; Assistant Satou through local Ollama Qwen3.5. No screen, camera, private files or personal memory sent to Companion cloud. Do not silently switch provider or send tools/cloud context across the boundary.
- **Tools / memory:** preserve existing consent, allowlists, fail-closed boundaries and local memory handling. H14–H20 offline/evaluation-only authorization experiments do not authorize production execution.

## Required workflow for subsequent changes

1. Record branch, head SHA, scope and file-level change list before editing. Check local owner status and ensure custom/untracked files are backed up.
2. Create a new incremental feature branch from the **actually verified latest baseline**; do not cherry-pick stale versions over newer accepted behavior.
3. Write focused regression tests for the defect and previously accepted neighboring features. Do not modify unrelated UI/voice/providers/settings.
4. Run Python focused tests, applicable full regression, .NET build and desktop smoke where available; report exact tested branch and commands. Owner runs Windows microphone and visual acceptance.
5. Document implementation, test evidence, untested risks and rollback SHA/branch in `docs/PROJECT_STATUS.md` and a stage-specific note. Never label an untested fix as accepted.
6. Do not continue to a new stage until the owner reports the current hardware/UX acceptance outcome.

## Current outstanding decision

**S15 C6.7.2 Windows acceptance is pending.** The owner is actively testing the latest Mic update. Await evidence; preserve and diagnose any failing real-world speech/noise scenario before starting the next code feature.

*Documentation-only checkpoint; no production, .env, assets or settings modifications.*
