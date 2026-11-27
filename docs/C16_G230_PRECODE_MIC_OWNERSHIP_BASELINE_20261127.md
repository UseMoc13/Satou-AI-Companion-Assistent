# C16-G23.0 Pre-code backup — Capri Mic gesture ownership (2026-11-27 WIB)

**Committed BEFORE any G23 source change.** Branch `feature/c16-g23-0-mic-ownership-preflight` was created from `feature/c16-g22-4-live-rate-reason-and-window-controls`, which already includes isolated test-import correction commit `486dc2e0dfad66ae9c68a53a26fc2cae9e9a67e5` and the owner Windows evidence `docs/C16_G224_OWNER_WINDOWS_QA_20261127.md`.

## Owner-supplied evidence
- Latest owner `Pasted text(20261127-130405).txt`: G22.4 focused/import **ERROR**, curated G9 **FAILED** (expected 25 new tests, observed import error), .NET desktop build SUCCESS (existing CS0649), smoke **867 checks/0 failures PASS**, Capri Voice F9 ready. Owner says "sepertinya sudah aman; lanjutkan projeknya", which supports continuing *offline planning/preflight*, not claiming G22.4 all-PASS.
- Root-cause test-only correction on parent branch removed invalid `BUTTON_WINDOW_MS` import and indirect `unittest.TestCase` import; G22.4 updated 25/25 and curated 1025/1025 **RETEST PENDING** on owner PC.
- No live gesture-with-F12 button-release or real voice+gesture concurrency matrix has been submitted. G23 live recording must remain OFF until approval and QA.

## Verified existing Mic/Voice architecture (read-only audit)
- `apps/satou-desktop/AvatarForm.cs` `ToggleCapriMicrophone()`: UI requests bounded `voice.control` toggle with random `mic-<32hex>` request ID via `WriteGuiPacket`. Uses `CapriMicControlPolicy.CanRequest` (requires `voiceReady`, managed Capri, not switching, not Studio/pending, voice.phase idle or recording) and 650ms rapid-repeat guard.
- `satou/voice/engine.py` `gui_voice_control`: single authoritative Python VoiceEngine event loop handles `toggle`, with replay detection on request ID, readiness and phase checks; GUI recording starts through existing F9 path. Manual mode default and experimental Mic auto-stop opt-in; no second recorder.
- `apps/satou-desktop/CapriGestureMappingPreferences.cs` and `satou/control/gesture_mapping_profile_g193.py` explicitly list `capri_mic_hold` as **draft-only**, NOT in the enabled runtime-action allowlist; enabling it currently blocks gesture Start before camera, correctly.
- `apps/satou-desktop/CapriUnifiedSessionPolicy.cs` exposes Mic availability read-only; this must never act as permission to start a recording.
- G23 roadmap requires pose event IPC with private session lease, strict ownership, a **separate human approval for Mic mapping**, no cancellation of manual F9 recording on finger loss, no auto-restart, and handling disconnected voice bridge, delayed stale acknowledgments, character switch, F12, pending transcript/confirmation.

## G23.0 planned guarded preflight (not a Mic runtime)
1. Create pure/side-effect-free C# `CapriGestureMicOwnershipPolicy`, a strict contract for allowed selected-gesture pose, fresh per-session lease/request IDs, human-approved Mic capability, VoiceEngine idle/ready, no GUI mic pending, no character switch, no manual-owned recording, and no unexpected flags.
2. Require explicit *accepted* VoiceEngine start acknowledgment matching both the session/owner request ID before a gesture release can request an end action. Never stop a recording just because `voice.phase == recording`; phase alone cannot prove ownership.
3. Test stale events, wrong session, replay, unapproved state, manual F9 capture, pending Mic, orphan/stale end, character switch, and stable 150ms+ pose input using .NET offline smoke. **All tests synthetic and no native audio/camera.**
4. Keep `capri_mic_hold` disabled in C# and Python runtime, no new UI toggle, no gesture-to-voice IPC, no changes to actual VoiceEngine recorder or `.env`. Later G23.1 may wire opt-in native Mic only after owner G22.4 retest and an independently permissioned one-recorder ownership protocol.

## Strong nonnegotiable limits
No auto camera/mic activation on Settings load, profile save, startup, AI messages, or slash palette. F12/STOP and manual F9 always work, mic loss may only stop a gesture-owned recording matching live VoiceEngine token; high-confidence voice.ready/phase verified at VoiceEngine, never trust sender-drawn text; no audio/frame/landmark contents over IPC or Groq/cloud; preserve privacy guard. No local git clean/reset, no owner personal-file mutation/force-push.

**G23.0 stage is strictly PREPARATION + fake QA; actual gesture microphone use is NOT ready.**
