# C16 G23.3b — Default-off Recorder-bound Owner Adapter

Date: 2026-11-27
Base: feature/c16-g23-3a-owner-ack-authority-contract
Branch: feature/c16-g23-3b-owner-recorder-adapter-disabled
Status: committed, owner Windows QA pending; **NO LIVE GESTURE MIC ENABLED**

## Owner-verified prior milestone G23.3a

- Owner Windows: G23.3a 10/10 PASS.
- Offline gesture QA: 1071/1071 PASS.
- Desktop build: PASS, legacy SettingsForm CS0649 warning.
- Avatar smoke: 892 checks, 0 failures.

## Source audit findings

- satou/voice/engine.py: VoiceEngine._start_recording and
  VoiceEngine._stop_recording are the single actual recorder path.
- VoiceEngine._handle('f9') owns normal manual recording.
- VoiceEngine._handle('gui_voice_control') routes the Capri toolbar
  mic through the same F9 handler when eligible, on the owner event loop.
- satou/cli.py binds the desktop mic control callback to that event loop.
- G23.1/2/3a modules were offline protocol/simulation only.

## New G23.3b code

- satou/voice/gesture_mic_engine_adapter_g233b.py:
  RecorderBoundMicAdapter can invoke owner-provided synchronous start/stop
  callbacks and checks phase plus actual stream-active callback after
  each operation. G23.1/G23.2 consent/lease and owner-scoped request IDs
  are reused. Tokens are generated within the adapter only after
  observing recording state.
- Default is OFF. Separate booleans for gesture and mic consent.
- Existing manual recorder cannot be borrowed or stopped.
- Bad owner/session, repeated release and unready phase are rejected.
- Start/stop exceptions and uncertain state latch a blocked condition
  instead of claiming success. This condition requires explicit
  owner-level cleanup outside the adapter.
- 12 offline fake-recorder tests added; total expected QA 1083.

## IMPORTANT: not live

No changes have been made to satou/voice/engine.py,
satou/desktop_bridge/voice_feed.py, satou/cli.py, settings or desktop UI.
This adapter is not constructed or registered by the real app.
All tests use a synthetic fake recorder; successful callback tests
**DO NOT** establish camera or real microphone functionality.

## Production integration gates (G23.3c)

1. Construct the adapter only from VoiceEngine's owning event loop with
   its real _start_recording/_stop_recording callbacks and an actual
   stream check, never in the GUI reader thread.
2. Implement explicit Mic and Gesture user-facing consents, default OFF.
3. Define bounded gesture start/release transport with actual owner-loop
   ACK; never use generic voice.control toggle or accept GUI-supplied
   owner tokens.
4. Define F9/ESC/F12 interactions with an active gesture-owned mic;
   ensure no accidental submit, duplicate stop or forced manual teardown.
5. Handle camera disconnect/GUI crash by owner-scoped **cancel** in
   VoiceEngine, not merely deleting an owner token.
6. Test device errors, stale ACK, held pose, noise, minimum and maximum
   capture, and user changes to settings during a recording.
7. Run desktop build and smoke, then native Windows camera+mic QA.

## Owner Windows tests

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3b-owner-recorder-adapter-disabled
python -m unittest discover -s tests -p "test_c16_g233b_recorder_adapter.py" -v
python -m unittest discover -s tests -p "test_c16_g9_offline_qa_bundle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Targets: 12/12 G23.3b, 1083/1083 offline, 9/9 legacy mic,
successful desktop build and unchanged avatar smoke.
Owner validation is NOT YET DONE.
