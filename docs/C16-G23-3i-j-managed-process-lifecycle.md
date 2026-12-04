# G23.3i / G23.3j — Managed Gesture Process Lifecycle

Baseline verified on owner Windows: G23.3h 12/12, offline 1139/1139,
legacy Mic 9/9, avatar smoke 892/892, build PASS (legacy CS0649 warning).

## G23.3i: production-process identity bridge

- CapriGestureProcess.cs now mints per-process GUID session IDs. Only the
  owning .NET Process object generates start/confirmed-exit events.
- The parent subprocess watcher requires actual OS termination confirmation.
  An early stdout EOF triggers cooperative STOP and wait, not session release.
  Never permit a second camera while the first is unconfirmed.
- AvatarForm.cs emits strictly bounded `gesture.session` start/exit
  JSON to its existing locally managed Python voice bridge.
- The python VisualVoiceFeed parser validates strict JSON grammar,
  duplicate JSON keys, version, request and session IDs; no audio, camera
  image, transcript, memory or owner token in these events.
- CLI enqueues lifecycle events to the VoiceEngine owning thread.
- VoiceEngine tracks a bounded-replay managed session identity. A
  matching exit cancels only a gesture-owned recorder, never manual F9.

## G23.3j: GUI transport disconnect

- Python VisualVoiceFeed signals transport EOF/disconnect to the
  VoiceEngine owner event loop even if the child process does not send exit.
- The owner loop cancels the matching gesture-owned recorder and marks
  the local GUI process identity unbound.
- A recorder driver failure retains the owner lease and remains blocked.
- 10 G23.3i plus 7 G23.3j isolated tests; expected offline QA 1156.

## Explicit limits

The existing UI/gesture runtime still has NO microphone hold-pose transport
and no independent per-session microphone consent dialog. Therefore this
phase is NOT live Hold-to-Talk, and gesture microphone remains OFF.
The managed .NET process is the parent that observes child lifetime; an
untrusted child stdout line is NOT an authentication credential.
Physical Windows end-to-end tests remain pending.

## Owner verification

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3i-j-managed-session-consent
python -m unittest discover -s tests -p "test_c16_g233i_managed_session_bridge.py" -v
python -m unittest discover -s tests -p "test_c16_g233j_managed_disconnect.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

Targets new suites 10/10 and 7/7, total offline 1156/1156,
legacy voice 9/9, .NET build success and desktop smoke 892/892.
Do not claim Windows PASS before owner executes these.
