# C16 G23.3u — Discord bounded mouse movement compatibility fallback

Date: 2026-11-27
Branch: feature/c16-g23-3u-discord-bounded-mouse-fallback
Base: feature/c16-g23-3t-cursor-move-rejection-pause
Status: committed; Windows QA and physical Discord validation PENDING

## Verified prior owner evidence

Owner Windows log Pasted text(20261127-164319).txt confirms:
- G23.3t individual tests including 6/6 cursor rejection PASS.
- G9 full offline QA **1240/1240 PASS** (camera OFF, cursor_moves=0, cloud OFF).
- .NET desktop build PASS (pre-existing CS0649 warning).
- Avatar smoke **902/902 PASS**.
- Physical: entering Discord NO LONGER kills the camera/gesture session;
  but cursor movement and clicking inside Discord still do not work.
  A side-by-side Notepad window is controllable by gesture.
- Shaka microphone gesture remains owner-confirmed NOT WORKING and
  indefinitely deferred. This release does NOT change its classifier.

## Diagnosis and bounded fallback

The pointer backend uses Win32 `SetCursorPos` for cursor movement,
while mouse button clicks/scroll use `SendInput`. G23.3t prevented
terminal camera exits when `SetCursorPos` returned false, but did not
offer any other Win32 cursor-movement method.

G23.3u adds a single *relative mouse-move* SendInput packet as a
compatibility fallback **ONLY after the normal SetCursorPos fails**.
It does not send clicks, scrolls, keyboard events, URLs, application
names, paths or arbitrary absolute jumps.

The fallback is enabled ONLY for the explicitly consented native
Windows Capri camera session. It is OFF by default in all other
contexts. Additional checks require:
- exact integer target/current positions inside the OS virtual display;
- one per-axis movement bounded to at most **64 px**;
- no physical mouse button held and no F12 emergency key down;
- no gesture-held synthetic left or right mouse button;
- exactly one SendInput MOVE packet with no retries;
- expected cursor position readback within 6 px;
- existing parent gate postcheck, cursor safety, lease and session caps.

If the fallback is rejected, ignored, or readback mismatches, normal
G23.3t behavior remains: pause gesture input, keep camera alive and
require Open Palm before rearming. Click/drag/scroll are not attempted
on the failed movement frame. No elevation or integrity workaround
is introduced.

**Important limitation:** Windows may block SendInput due to UIPI,
secure/elevated desktop, other application integrity boundaries,
mouse capture/raw input, or apps that deliberately ignore synthetic
events. A fallback that works for ordinary apps is not proof it
will work inside Discord or exclusive fullscreen software.
Do not bypass Windows security, inject into protected processes,
or falsely claim app-specific cursor control.

## Scope

- `satou/control/gesture_cursor_fallback_g233u.py`:
  pure bounded relative movement policy
- `satou/control/gesture_windows_input_g14.py`:
  native fallback after failed SetCursorPos, with readback
- `satou/control/gesture_runtime_g14.py`:
  per-session explicit opt-in (no new camera/microphone permissions)
- `tests/test_c16_g233u_bounded_mouse_fallback.py`:
  12 synthetic tests, no OS input
- QA G9 expected **1252/1252**
- .NET desktop smoke expected 902/902, unchanged

## Owner Windows validation

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3u-discord-bounded-mouse-fallback
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3u_windows_acceptance.ps1
```

Expected, NOT YET owner-verified:
- G23.3u 12/12
- G9 full offline 1252/1252
- Legacy Mic 9/9
- Desktop .NET build PASS; old CS0649 allowed
- Avatar smoke 902/902

After QA, launch `.\Start-Capri-Full.cmd` and Start Gesture
with the existing human-clicked consent.

Physical acceptance, limited to one controlled comparison:
1. Notepad and Capri Settings remain controllable (regression).
2. Open Discord in a normal, non-elevated window alongside Notepad.
3. Try moving the cursor into Discord using the existing cursor gesture,
   then a simple authorized gesture click in a harmless empty UI area.
4. If cursor movement remains blocked, confirm camera remains ACTIVE;
   do not repeatedly spam gesture clicks. Switch back to Notepad,
   release physical buttons, Open Palm >=300ms, and resume control.
5. If mouse movement works but clicks do not, record ONLY this distinction:
   `pointer=YES, click=NO`. If both fail: `pointer=NO, click=NO`.
   Never send Discord chat content, window titles, screenshots, raw camera
   frames, personal credentials or private audio as diagnostic material.
6. F12 and Stop/Release still terminate gesture promptly.

If Discord is run "as administrator" while Capri is not, Windows
security levels can block synthetic input. Compare only with
matching normal-user privilege levels; DO NOT suggest elevating
Capri or bypassing OS protections to force an app interaction.

This milestone must NOT be merged or declared stable without
owner Windows QA and Discord physical acceptance.


## Windows owner QA and Discord validation checkpoint — 2026-11-27

Owner provided `Pasted text(20261127-165117).txt`. G23.3u
individual Python suites including the 12/12 bounded-movement cases
were PASS. The G9 full offline regression STOPPED with two failures
in the **pre-existing G19.6 synthetic camera suite**:
- `test_failed_async_reader_falls_back_only_before_gate_is_armed`
- `test_native_worker_mock_runtime_respects_stop_and_release`

The failures produced fixed diagnostic
`failure phase=camera_open kind=value` because the new
`isinstance(cursor, GestureWindowsCursor)` check was executed while
that class constructor was patched by the test harness; a mock
is not a valid second argument to `isinstance`. This is a
**QA-harness compatibility error**, not proof of an actual camera failure.
The fix removes the `isinstance` dependency and checks a stable
`native_move_fallback_capable=True` flag on the actual cursor
class instead. Real Capri's concrete backend has this capability;
older injected fake cursors do not. The fallback remains
default-OFF outside an approved native session. No other mouse
injection, F12, camera read or consent rules changed.

After this hotfix, the same script must be rerun; full G9 target
still **1252/1252**, .NET desktop build and avatar smoke 902/902
remain NOT owner-verified on this branch after the earlier failure.

Physical Discord report:
- On a Discord **fullscreen** window, gesture cursor still
  cannot move.
- During Discord screen-sharing with Notepad displayed side by side,
  gesture Notepad interactions work but Discord gesture clicks
  do not register.
- This is a distinct **target-app input acceptance** issue,
  not the prior camera/process STOP problem. We have NOT
  demonstrated that Discord accepts either injected pointer
  movement or mouse buttons in these contexts.

Windows API constraints relevant to investigation:
- `SetCursorPos` respects the rectangle maintained by
  `ClipCursor` and requires the process' current input desktop.
- `SendInput` is subject to Windows UIPI: input may be sent only
  to equal or lower integrity levels; even the return code does
  not reliably distinguish UIPI rejection from other causes.
- We will not elevate Capri, clear an application's cursor
  confinement, post forced Win32 click messages into Discord,
  inject into Discord's process, or circumvent Windows input
  isolation to make these gestures appear to work.

Next owner comparison after QA:
1. Is Discord itself running normally (NOT Run as administrator),
   at the same user privilege level as Capri? Do not modify
   system security levels or run Capri as administrator.
2. Check ordinary Discord window vs maximized/borderless fullscreen
   and report `cursor=YES/NO`, `click=YES/NO`.
3. Check that the **physical mouse** can interact with the
   same Discord window, while gesture Notepad still works.
4. Share only the fixed gesture status and the above flags,
   not camera frames, Discord window content, screen share
   images or private messages.

If the foreground app does not accept both documented
Windows input APIs, that environment must be documented
as unsupported rather than adding an unsafe bypass.

Quick QA recheck:
```powershell
git fetch origin
git pull --ff-only
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3u_windows_acceptance.ps1
```
