# C16 G23.3g — Gesture Runtime Exit to VoiceEngine Owner Bridge

Date: 2026-11-27
Base: feature/c16-g23-3f-owner-interrupt-policy
Branch: feature/c16-g23-3g-gesture-runtime-exit-bridge
Status: Committed; Windows owner QA pending; live Hold-to-Talk remains OFF.

## Owner-verified baseline (uploaded 2026-11-27 console)

- G23.3f internal owner interrupts: 10/10 PASS
- G23.3e recovery: 7/7 PASS
- Offline QA: 1116/1116 PASS, camera OFF, cursor moves 0, cloud OFF
- Legacy mic bridge: 9/9 PASS
- .NET desktop build PASS with pre-existing SettingsForm.cs CS0649 warning
- Desktop avatar smoke: 892 checks, 0 failures

## Audited actual camera producer

The production G14 gesture child runtime is satou/control/gesture_runtime_g14.py.
It uses stop_requested, checks cursor.f12_pressed(), and returns G14Result
with a bounded reason. Reasons observed in code include emergency_f12,
operator_stop, camera_read_failed, camera_frame_stalled,
camera_worker_join_timeout, manual_pointer_takeover, session_runtime_failed.

Child process stdout is an untrusted status channel, not proof of a mic
owner. A genuine bridge must associate the managed child process with
the exact gesture session at the trusted parent before any mic cleanup.

## G23.3g implementation

- satou/control/gesture_mic_runtime_exit_g233g.py implements exact
  allowlisted translation from authenticated G14 runtime reason into
  the G23.3f owner interruption reason: f12, camera_stopped,
  camera_disconnected or bridge_disconnected. Unknown reasons fail closed.
- satou/voice/engine.py accepts the new internal event
  gesture_runtime_exit_internal only with its per-instance private key.
  It sends the session to the G23.3d exact-owner cancel method.
  The existing F9 and GUI mic toggle are NOT used.
- tests/test_c16_g233g_runtime_exit_bridge.py adds 11 isolated cases:
  mappings, bad inputs, private key, wrong session, F12 idempotence,
  camera failure and malformed event handling.
- Fixed G9 offline QA target updated to **1127**.

## IMPORTANT: no live parent-to-VoiceEngine connection

No trusted parent currently emits gesture_runtime_exit_internal,
and no external camera or GUI worker can obtain the private event-loop
key. This milestone creates the checked receiver and mapping layer
but does not falsely claim end-to-end F12/camera disconnect. Live
gesture mic remains disabled by default and has NO settings toggle.

## Before activation

- Bind authenticated child process lifecycle/session IDs to VoiceEngine
  on the parent side, without trusting arbitrary child stdout.
- Handle abnormal child exit and hard process kill even if G14Result
  cannot be delivered. Cancel only the matching mic owner.
- Independent user Mic consent and Hold-to-Talk setting default OFF.
- Bounded IPC, verified owner ACK, no cloud/camera/audio/text in
  control messages.
- Ensure no owner transition when cursor pose changes quickly.
- Physical Windows webcam and microphone test after synthetic parity.

## Owner Windows commands

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3g-gesture-runtime-exit-bridge
python -m unittest discover -s tests -p "test_c16_g233g_runtime_exit_bridge.py" -v
python -m unittest discover -s tests -p "test_c16_g233f_owner_interrupts.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Targets G23.3g 11/11, G23.3f 10/10, offline QA 1127/1127,
legacy mic 9/9, desktop smoke 892/892. Owner Windows validation pending.
Do not commit or delete local untracked files.
