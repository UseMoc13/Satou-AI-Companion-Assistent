# C16 G23.3e — Stale Event and Recorder Recovery Safety

Date: 2026-11-27
Branch: feature/c16-g23-3e-owner-recovery-stale-events
Base: feature/c16-g23-3d-mic-owner-lifecycle-guard
Status: committed, awaiting Windows QA; camera-to-mic feature remains OFF.

## G23.3d owner Windows validation received

- Lifecycle tests 10/10 PASS
- G9 offline synthetic bundle 1099/1099 PASS
- S15 legacy mic tests 9/9 PASS
- .NET desktop build successful with preexisting SettingsForm.cs CS0649
- Avatar smoke 892 checks, 0 failures

## Actual bug identified and corrected

Previously, VoiceEngine's quit handler tried owner-specific cancellation but
continued to generic _stop_recording(discard=True) if the gesture-owned
recorder failed to close. Shutdown finally had the same unsafe fallback.
That could cause an unverified second close on an uncertain recorder.

G23.3e records whether a gesture owner existed before cancellation and
prevents generic fallback in quit and finally. Failed closure keeps its
owner record and a blocked state for investigation. It does not claim the
physical mic is closed if the driver remains uncertain.

Also, delayed mic_silence_timeout events can no longer send a gesture-owned
recording for transcription or voice confirmation. Such a timeout triggers
owner-only cancellation first. Legacy GUI/manual silence behavior is kept
when no gesture owner exists.

## New regressions

tests/test_c16_g233e_stale_event_recovery.py: 7 isolated synthetic tests
cover stale submit/verify timeout, successful and failed quit, disabling
during recording, wrong-session abort, and phase/stream mismatch.
The fixed offline suite target becomes 1106.

## Still not enabled

No camera/gesture callback, explicit user Mic consent UI, F12-to-owner
wiring, transport ACK, public IPC, or settings-driven activation has been
added. The new tests use fake recorder states only.

Remaining gates before enabling gesture Hold-to-Talk:
- Owner-loop recovery of driver errors (including failed shutdown) without
  false state claims or double-closing an uncertain stream
- Actual camera/F12/disconnect lifecycle; stream owner must confirm cancel
- Explicit separate opt-in for both camera/gesture and microphone
- Bounded, replay-safe, owner-scoped IPC; no audio or text payloads
- Manual Windows F9 / Capri mic / camera / Hold-to-Talk acceptance tests

## Windows owner verification

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3e-owner-recovery-stale-events
python -m unittest discover -s tests -p "test_c16_g233e_stale_event_recovery.py" -v
python -m unittest discover -s tests -p "test_c16_g233d_owner_lifecycle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Targets G23.3e 7/7; lifecycle 10/10; offline 1106/1106;
legacy mic 9/9; smoke 892/892. No tests on user Windows have been
claimed for this milestone. Do not stage unknown untracked local files.
