# C16 G23.3f — Owner-scoped F12 / Camera / Consent Interrupt Policy

Date: 2026-11-27
Branch: feature/c16-g23-3f-owner-interrupt-policy
Base: feature/c16-g23-3e-owner-recovery-stale-events
Status: committed; owner Windows QA pending; **camera-to-microphone runtime remains OFF**.

## Prior owner Windows verification (G23.3e)

- New recovery tests 7/7 PASS.
- G9 fixed offline QA 1106/1106 PASS, camera OFF, cursor moves zero, cloud OFF.
- Legacy S15 GUI Mic bridge 9/9 PASS.
- Desktop .NET build PASS, known legacy CS0649 warning.
- Avatar smoke 892/892 PASS.

## Implementation

The new `satou/voice/gesture_mic_interrupt_g233f.py` module strictly validates
internal owner interrupt arguments with **exact keys only**:
`{"session_id": "<32-lowercase-hex>", "reason": "<allowlisted reason>"}`.

The six approved reasons are:
- `f12`
- `camera_stopped`
- `camera_disconnected`
- `bridge_disconnected`
- `consent_revoked`
- `settings_disabled`

`VoiceEngine._gesture_mic_owner_event` recognizes `interrupt` only when
called through its private, instance-specific owner-loop key. Its dispatch
passes the exact session ID to `RecorderBoundMicAdapter.cancel_owned`.
That adapter stops only an exact gesture-owned recorder; ordinary F9
and the Capri toolbar Mic are not used for interruption. A repeated,
wrong-session, untrusted or unknown-reason event cannot stop the owner.
A driver-stop failure retains owner proof and latches a hard block.

The milestone introduces 10 synthetic tests under
`tests/test_c16_g233f_owner_interrupts.py`, extending the total
offline fixed count to 1116.

## Critical limitation

No live F12, camera stop, bridge disconnect, or Settings callback has
been connected to this internal event yet. The tests invoke internal
owner-loop methods in isolation using fake mic state. Consequently
none of these externally initiated interruption mechanisms is proved
to work at runtime. The microphone gesture feature is not enabled.

## Next live integration gates

1. Identify the gesture controller's true F12/camera stop and child
   process disconnect producers, including their restart/session IDs.
2. Map them to a bounded one-way event transport; never expose the
   private owner-loop key or owner token to untrusted GUI/camera input.
3. Add independent, explicit Mic consent in Capri settings (default OFF);
   changing it during recording must revoke the matching owner.
4. Verify runtime recorder state and ACK before telling the UI recording
   started/stopped, and only after receiver-side owner checks.
5. Test fast gesture transitions, duplicate/stale packet replay,
   camera unplug, OS device exceptions, F9 and toolbar Mic conflicts.
6. Run native Windows real-mic and camera acceptance before activation.

## Owner Windows validation

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3f-owner-interrupt-policy
python -m unittest discover -s tests -p "test_c16_g233f_owner_interrupts.py" -v
python -m unittest discover -s tests -p "test_c16_g233e_stale_event_recovery.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Targets: new G23.3f 10/10; previous G23.3e 7/7; fixed
offline 1116/1116; legacy mic 9/9; avatar smoke 892/892.
Not tested on owner Windows yet. Keep untracked local files out of Git.
