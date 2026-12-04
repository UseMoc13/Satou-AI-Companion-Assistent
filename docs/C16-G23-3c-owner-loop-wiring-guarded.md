# C16 G23.3c — Owner-loop wiring scaffold (guarded, disabled)

Date: 2026-11-27
Branch: feature/c16-g23-3c-owner-loop-wiring-guarded
Base: feature/c16-g23-3b-owner-recorder-adapter-disabled
Status: committed; Windows owner QA pending; no live camera/GUI gesture mic

## Owner verified baseline

User Windows evidence (2026-11-27):
- G23.3b mocked recorder adapter 12/12 PASS.
- Offline gesture QA 1083/1083 PASS; camera OFF, cursor 0, cloud OFF.
- S15 legacy mic bridge 9/9 PASS.
- .NET desktop build succeeded with the existing CS0649 warning.
- Desktop avatar smoke 892 checks, zero failures.

## Implemented

- satou/voice/engine.py constructs the existing G23.3b RecorderBoundMicAdapter
  as a private instance. It is default OFF, without any production caller
  invoking enable().
- The callbacks refer to the existing single VoiceEngine start/stop recorder
  methods and observe actual _stream.active plus current phase.
- The private-key-scoped `gesture_mic_owner_internal` event is handled only
  through VoiceEngine's normal _handle event loop, with malformed arguments
  rejected. No GUI/camera/IPC/CLI path can produce this capability.
- Six isolated mocked engine tests were added in
  tests/test_c16_g233c_engine_owner_hook.py.
- Fixed offline suite count rises from 1083 to 1089.

## NOT IMPLEMENTED, NOT YET SAFE TO ENABLE

This is an **internal wiring scaffold**, not a user-facing gesture mic feature.
There is no gesture mic settings toggle, live IPC request or response,
mic owner token transport, camera pose binding, or runtime consent UI.

CRITICAL: Existing F9/ESC, timeouts, GUI mic controls and process shutdown
are not yet made gesture-owner-aware. This means enabling the adapter outside
these synthetic tests before implementing cleanup/interaction policy is
prohibited. Specifically, F9/ESC/quit can bypass an adapter-owned lease and
leave it inconsistent. Never manually invoke enable() in production now.

## G23.3d required implementation gates

1. Before live enable, design the complete F9, ESC, F12, quit,
   auto-timeout, disconnect and camera-stop owner-cancel policy.
2. Enforce safe cleanup in authoritative VoiceEngine loop including
   actual stream close verification; avoid generic F9 toggles.
3. Independent explicit gesture and mic consents must default OFF.
4. Add strict bounded IPC and owner ACK; do not transmit audio/text.
5. Bind hold gesture configurable in Capri settings, avoiding cursor pose
   conflicts. Camera worker never calls microphone directly.
6. Execute tests for stale/duplicate requests, wrong sessions, disconnect,
   driver errors, rapid gesture switching and manual F9 conflicts.
7. Windows real mic and camera acceptance only after all gates pass.

## Required Windows owner validation

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3c-owner-loop-wiring-guarded
python -m unittest discover -s tests -p "test_c16_g233c_engine_owner_hook.py" -v
python -m unittest discover -s tests -p "test_c16_g9_offline_qa_bundle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Expected: G23.3c 6/6; offline QA 1089/1089; legacy mic 9/9;
desktop smoke 892/892. Never claim PASS before owner Windows run.
