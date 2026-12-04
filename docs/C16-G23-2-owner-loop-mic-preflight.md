# C16-G23.2 — Owner-loop Mic Adapter Preflight

Date: 2026-11-27
Base: `feature/c16-g23-1-owner-scoped-mic-protocol`
Branch: `feature/c16-g23-2-owner-loop-mic-adapter-preflight`
Status: **implementation committed; owner Windows regression pending**

## Verified owner evidence provided for G23.1

- G23.1 owner protocol: 25/25 PASS.
- Legacy S15 C6.5 mic bridge: 9/9 PASS.
- C16 G9 offline suite: 1050/1050 PASS, camera OFF, cursor moves 0, cloud OFF.
- Desktop .NET 10 build passed, with existing CS0649 warning.
- Avatar smoke: 892 checks, zero failures.
- Manual F9 mic was able to record, transcribe, answer and play Capri's TTS.
- These do **not** establish that gesture-to-mic live integration works.

## Implemented in G23.2

1. `satou/voice/gesture_mic_owner_gate_g232.py`: side-effect-free
   `OwnerLoopMicPreflight` staging of validated gesture Mic IPC intents,
   including independent gesture/mic consent gates and idle-only start.
2. G23.1 ledger is reused; synthetic owner-loop verification is mandatory
   for accepting start ACK. An ordinary GUI packet cannot be considered
   an authoritative VoiceEngine ACK.
3. Stop requires exact session, token, fresh request, and recording state.
   A normal hold issues owner-scoped **submit** intent; short hold and
   emergency issue owner-scoped **cancel** intent.
4. `tests/test_c16_g232_owner_loop_preflight.py`: 11 synthetic tests
   for state, permission, ownership, replay and teardown.
5. Offline QA allowlist extended from 1050 to **1061 expected** tests.

## Explicit safety boundaries

- No live registration with `VisualVoiceFeed`, `VoiceEngine`, GUI
  mic button, hotkeys, hand tracking, camera, OS input or recorder.
- No permission to start/stop live mic has been added.
- No audio, transcript, memory or screen data is included in Mic IPC.
- F9/manual mic and legacy `voice.control` remain unchanged.
- This preflight object issues intents, **not proof that recorder
  actually started or stopped**. Caller must implement authoritative
  ACK handling before enabling Mic dispatch.
- The `owner_loop_verified` boolean is a synthetic test seam,
  **not a trust primitive**. Live integration must only invoke ACK
  from within the actual VoiceEngine owner event loop after verifying
  the recorder state and generating the owner token itself.

## Owner Windows validation (required)

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-2-owner-loop-mic-adapter-preflight
python -m unittest discover -s tests -p "test_c16_g232_owner_loop_preflight.py" -v
python -m unittest discover -s tests -p "test_c16_g231_mic_owner_protocol.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

Expected G23.2 tests: 11/11; combined offline expected: 1061/1061.
Do not claim PASS before the owner actually runs these commands.

## Next: G23.3 guarded owner-loop integration

- Introduce a live owner-loop event source, never a second recorder.
- Bind ACK to the actual recorder's state and an internally minted,
  unguessable owner token; ensure stale and duplicate ACKs fail closed.
- Add independently visible Mic opt-in, user-selectable hold gesture,
  and clear busy/rejected indicators, default OFF.
- Define microphone ownership conflict rules (manual F9 vs gesture),
  timeouts, bridge disconnect, UI close and F12 emergency cancel.
- Require manual Windows real-mic/GUI acceptance after static,
  synthetic and desktop smoke gates, without replacing legacy F9.
