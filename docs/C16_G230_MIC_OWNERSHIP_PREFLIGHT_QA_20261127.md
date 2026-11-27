# C16-G23.0 — Gesture Hold-to-Talk Capri: pure Mic ownership preflight

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g23-0-mic-ownership-preflight`  
**Parent:** `feature/c16-g22-4-live-rate-reason-and-window-controls` (contains G22.4 test-only import correction `486dc2e0`)  
**Immutable G23 baseline (committed BEFORE source changes):** [C16_G230_PRECODE_MIC_OWNERSHIP_BASELINE_20261127.md](C16_G230_PRECODE_MIC_OWNERSHIP_BASELINE_20261127.md), commit `a0f803be9d037036b5e7172abfeca5a80e1e79d7`.

> **G23.0 IS PREPARATORY CODE ONLY. The user cannot yet activate a gesture-controlled microphone.** No Mic/VoiceEngine implementation or runtime mapping is enabled. Windows .NET builds, smoke and G22.4 Python tests on this branch are **PENDING**. NEVER claim real hold-to-talk works. The next live G23 milestone requires a separate permission and consent audit plus owner G22.4 retest.

## Actual parent owner evidence (log 20261127-130405)

- G22.4 focused **FAILED import**, zero new test methods ran; G9 curated **FAILED** at G224 suite import (expected 25, observed 1 error), so **1025/1025 was not achieved**.
- .NET desktop build **SUCCESS** with existing CS0649 only, desktop smoke **867 checks, 0 failures PASS**, Capri Voice F9 ready.
- Parent test-only hotfix corrected an unneeded import of undefined `BUTTON_WINDOW_MS` from `gesture_three_modes_g14` and prevented indirect unittest discovery of imported G22.2 TestCase by importing its module instead. **G22.4 Windows retest still pending**. See [owner Windows receipt](C16_G224_OWNER_WINDOWS_QA_20261127.md).
- Owner subjectively says current app appears safe and asks to continue; no real F12/microphone concurrent capture tests supplied.

## G23.0 security design, with no recording

Audit of existing code:
- Capri toolbar Mic calls `AvatarForm.ToggleCapriMicrophone()`. It uses `CapriMicControlPolicy.CanRequest()`, a unique `mic-<guid>` request ID, and the inherited private `voice.control` pipe.
- `satou/voice/engine.py` is the only microphone owner; `gui_voice_control` validates `voice.ready`, Capri character, phase, pending transcript and worker status, and calls existing F9 state machine.
- Gesture mapping `capri_mic_hold` is explicitly **draft-only**; C# `RuntimeActionIds` and Python `SUPPORTED_RUNTIME_ACTIONS` both still reject active Mic action at Start.
- The current `voice.control` API accepts `toggle`, but **a blind toggle is unsafe** as a gesture release mechanism: it might stop an unrelated manual F9 recording or begin recording after a stale release.
- Mic auto-stop is experimental, OFF by default in S15 C6.7.4; no G23 changes to noise thresholds, Whisper/STT, F8 confirmation, TTS, or model/provider.

**New pure source:** `apps/satou-desktop/CapriGestureMicOwnershipPolicy.cs`.

The static, side-effect-free preflight requires:
1. Two distinct, nonempty GUIDs for local gesture-session and Mic start-request; **both explicit gesture session consent and a future separate Mic capability consent**.
2. Exact **Hold-only Mic mapping**, stable pose dwell >=300ms (guard against short jitter) and <=15s.
3. Managed Capri, character Capri, authoritative `voice.ready`, voice phase exactly **idle**. Switching characters, Studio request, existing pending GUI Mic, pending gesture Mic, manual F9 recording, processing, confirming, speaking and unknown phase are all denied.
4. Only an explicit **accepted VoiceEngine acknowledgment** matching gesture session ID + Mic request ID + a **separate voice-owner token** proves ownership. A phase of `recording` by itself is never proof.
5. Only if current session ID and actual VoiceEngine owner token STILL match, bridge remains available, authoritative voice phase is `recording`, and pose release/loss or emergency stop was observed, can a future trusted owner controller request an **owner-only** end. Normal release at >=500ms yields `SubmitOwnerOnly`, emergency F12 or short capture yields `CancelOwnerOnly`; mismatches yield `None`.
6. This returns **only an enum/intention** in a pure C# helper. It does NOT send a `voice.control` toggle, send audio commands, subscribe to gestures, open a Mic, or mutate WinForms/VoiceEngine; the actual VoiceEngine owner token and submit/cancel IPC do not exist yet. They must be built with owner validation in a separate later G23.x milestone.

The helpers are not a replacement for native per-session consent, token authenticity or VoiceEngine authoritative checks. No tool, keyboard, cloud, file/screen/landmark sharing is added.

## Changes

- New `apps/satou-desktop/CapriGestureMicOwnershipPolicy.cs`: `CanPrepareStart`, `AcceptVoiceOwnerAck`, `OnPoseReleased`, 300ms stable pose, 500ms minimal submit duration, `None/SubmitOwnerOnly/CancelOwnerOnly` pure enum. Isolated from actual microphone backend.
- `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: includes the new policy class in the self-contained smoke compilation.
- `apps/satou-desktop-smoke/Program.cs`: **15 new offline smoke assertions** verifying dual human consent, exact Hold, jitter dwell, managed/Capri/voice.ready, manual F9/existing pending, owner ACK/session IDs, stale tokens, emergency cancel, min recording duration and **Mic action still draft-only**.
- Docs README, project status, gesture tracker, roadmap refreshed. No Python production changes and no Python new tests: parent G9 curated target remains **1025/1025**, pending owner rerun. C# smoke target becomes **882 checks/0 failures** (parent 867+15), pending owner execution.

## QA commands (PowerShell, owner Windows)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g23-0-mic-ownership-preflight
python -m unittest discover -s tests -p "test_c16_g224_live_rate_diagnostics.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Expected targets ONLY:**
- G22.4 corrected focused **25/25 PASS** (was import ERROR on owner's previous run)
- G9 curated **1025/1025 PASS** (was FAILED on owner's previous run)
- .NET desktop build SUCCESS (historical CS0649 warning tolerated)
- Desktop smoke **882 checks, 0 failures PASS**
- Capri Voice F9 and manual GUI Mic unchanged, no G23 gesture Mic capability present

Do not turn those targets into PASS without logs. If any regression is observed, hotfix G22.4/G23.0 first, without activating gesture microphone.

## Next G23.1 (NOT yet implemented)

Require owner actual Windows G22.4 regression and F12/STOP/hold release acceptance; add separate **Opt-in Mic Gesture** human confirmation (not reused camera permission); add bounded session-scoped pose enter/leave IPC with no images/landmarks; implement **start/stop/cancel with VoiceEngine authoritative owner token**, never `toggle`; preserve VoiceEngine single recorder; a stale release must never affect manual F9; test voice phase ACK loss, start latency, voice-ready loss, manual F9 reentry, character switch, camera fail, F12/STOP, noisy recognition and 20s bounded capture. Then opt-in live camera+mic QA before calling feature accepted.

**Owner local data:** never `git reset --hard`, `git clean`, `git add .`, forced overwrite or file deletion of .env, audio manifests, settings/mapping JSON, sprite packs or untracked files.
