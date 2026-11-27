# C16 G23.3q — Cross-application gesture continuity, Shaka limitation

Date: 2026-11-27
Branch: feature/c16-g23-3q-cross-app-continuity
Base: feature/c16-g23-3p-cross-app-owner-fixes
Status: committed; native Windows retest pending; NOT accepted on real hardware

## Owner evidence / decision

Owner log `Pasted text(20261127-161339).txt` confirms:
- G23.3p individual tests: PASS
- Gesture offline QA: **1216/1216 PASS** (camera OFF, cursor moves 0, cloud OFF)
- .NET desktop build PASS (historical CS0649 warning)
- Avatar smoke **902/902 PASS**
- Physical camera: Shaka STILL cannot reliably start Push-to-Talk
- Physical UI: Settings open/close, opening Discord, Notepad and other apps
  stops gesture, often when showing Open Palm even if preview survives.

The owner explicitly set **ONE FINAL Shaka ATTEMPT**. The most recent
classifier change from G23.3p is the last attempt. No more
threshold-lowering, gesture remapping or repeated Shaka experiments
are authorized. If Shaka fails again, record:
**`Shaka Hold-to-Talk — NOT WORKING (real camera, deferred)`.**
Keep Shaka selectable for reference but recommend using another
working finger pose instead. Do not claim it is fixed just because
synthetic Shaka tests pass.

## Root cause addressed in G23.3q

The earlier G23.3o / G23.3p camera loop handled many pointer moves before
the gate tick. But both `MappedGestureGate.tick()` and the legacy
`ThreeGestureGate.tick()` independently run `_input_safe()` and
could terminate the complete session on mouse button input or pointer
takeover between two checks.

The native, owner-consented Capri runtime now explicitly opts its
gate into `external_handoff_enabled=True`. ONLY for the two
recoverable external-app conditions `mouse_button_held` and
`manual_pointer_takeover`, the gate releases any synthetic held
button and returns a **paused external_pointer_handoff** event
instead of irrevocably marking itself finished.

The camera owner then cancels any gesture-owned Mic hold,
waits for physical mouse release, re-bases the OS cursor via the
existing recovery guard and requires a protected Open Palm to rearm.
An active gesture session is NOT restarted or re-consented because
of a Settings focus change. No camera frames or audio leave the device.

Fail-closed: F12, explicit STOP, failed synthetic button release,
invalid cursor state, session timeout, expired lease, camera failure
and untrusted gesture source still terminate or block.
Legacy/mock tests do not opt in, so historical termination behavior
is preserved.

The old avatar form's actual FormClosing shutdown is unchanged and
only applies to closing the main AvatarForm, not merely closing the
SettingsForm. Opening/closing Settings should NOT invoke shutdown.

## QA

Six new mock tests:
`tests/test_c16_g233q_cross_app_continuity.py` cover
external pointer handoff for mapped and legacy gate, physical mouse,
legacy fail-stop, F12 and invalid native cursor state.

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3q-cross-app-continuity
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3q_windows_acceptance.ps1
```

Expected (unverified): new 6/6, G9 offline **1222/1222**,
legacy Mic 9/9, desktop build PASS, avatar smoke **902/902**.

## One final physical acceptance

Launch `.\Start-Capri-Full.cmd`. Start Gesture with explicit
consent. Keep Capri Settings open; perform Open Palm until rearmed,
then try the cursor. Close/reopen Settings without stopping the main
AvatarForm; gesture should remain ACTIVE. Next switch using the
physical mouse to Notepad/Discord and then a normal borderless
fullscreen app. Release physical buttons, show Open Palm for
~300ms, verify cursor and scroll resume. F12/STOP must still stop.

Finally test Shaka ONCE with the already selected Gesture Control
pose, explicit microphone consent, selected/observed status and
hold/release. If Shaka still fails, **close its investigation and
record as unresolved**, use the other working pose.

If the cross-app session still ends, capture exact local
`[C16-G14] stopped: <reason>` or the fixed Capri status reason
rather than making speculative threshold changes. The existing
Windows error and native fullscreen limitations still apply; not
every exclusive game supports OS SendInput. Never upload webcam
frames, microphone audio or personal chat text for this diagnosis.

Do NOT merge into the stable branch until the owner confirms
cross-app physical behavior.
