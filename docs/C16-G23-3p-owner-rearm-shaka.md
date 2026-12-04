# C16 G23.3p — Owner feedback: Shaka, Settings cursor, physical mouse STOP

Date: 2026-11-27
Branch: feature/c16-g23-3p-cross-app-owner-fixes
Base: feature/c16-g23-3o-cross-app-session-shaka
Status: committed; owner Windows QA + real hardware re-test **PENDING**.

## Owner evidence from Pasted text(20261127-160151).txt

- G23.3o Python individual suites PASS (including 12/12 G23.3o).
- Full G9 offline QA **1208/1208 PASS**, camera OFF, cursor_moves=0, cloud OFF.
- .NET production Desktop build PASS (existing CS0649 warning).
- Desktop smoke **FAILED** at G23.3m migration test, line 5529.
- During physical testing: Shaka PTT still fails; cursor appears inactive
  when Capri Settings remains open; moving the physical mouse causes the
  gesture session to stop. These physical bugs were NOT detected by the
  offline test suite and must not be described as already resolved.

## Confirmed migration smoke bug

`apps/satou-desktop-smoke/Program.cs` serialized an obsolete mapping
into `legacyMicMappingRaw`, but the assertion compared unchanged
on-disk bytes to `legacyMicRaw` (a DIFFERENT earlier preferences JSON).
This guaranteed the G23.3m migration test could fail even when the
safe in-memory migration worked. The assertion now compares against
`legacyMicMappingRaw`. Production mapping migration was NOT changed.

## Cross-app and Settings rearm fixes

- Previously `neutral_rearm_after_handoff` caused runtime to send
  `None, UNKNOWN` to the mapping gate even on actual Open Palm.
  The G19 gate could never observe its own protected neutral state, so
  the user could hold Open Palm yet have no armed cursor after app focus
  changed. Fixed: only protected **Open Palm** reaches the gate during
  the transition. Other poses still cannot move/click/scroll.
- Unexpected repeated physical mouse cursor displacements while rearm
  is pending now use the same safe cursor baseline recovery rather than
  allowing the old native `manual_pointer_takeover` stop to fire.
- Physical mouse button state is checked AGAIN immediately before
  `gate.tick`, after costly camera inference. If a real click begins
  during inference, the runtime releases gesture-owned synthetic
  buttons, cancels a held gesture mic recording, requests a safe
  external handoff and does not process that frame as an OS input.
- Existing F12, STOP, lease revocation, invalid cursor state, inability
  to release a synthetic DOWN, camera failure and session cap still
  terminate or fail closed.
- Cross-app continuation remains limited to explicitly approved native
  Windows Capri sessions; the old synthetic/legacy behavior is preserved.

## Shaka extension

The strict Shaka fallback now accepts one additional clearly spread
thumb geometry case when the thumb IP segment is foreshortened in
camera perspective. All four non-thumb finger states still must be
confidently index/middle/ring folded, pinky extended; it will not treat
an ordinary pinky-only pose as Shaka without strong geometry evidence.
No change to other gestures, consent, record ownership, 300ms dwell,
20s cap or F9 manual.

**This is a hypothesis-driven classifier improvement, not proof of
physical Shaka recognition**. If Shaka still fails, do not keep
loosening thresholds blindly: compare `MIC shaka → <observed>` in
Capri Settings, and collect the permitted fixed diagnostic lines (no
webcam frames) to identify the recognizer boundary.

## Regression

New 8-test suite:
`tests/test_c16_g233p_cross_app_rearm.py` checks that Open Palm passes
during neutral rearm, other/mic poses are blocked, G19 mapping can
rearm with 150 ms Open Palm and cannot rearm from no-hand.

Run on owner Windows:
```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3p-cross-app-owner-fixes
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3p_windows_acceptance.ps1
git status --short --branch
```

Targets, NOT YET owner verified:
- G23.3p 8/8; older G23.3o 12/12
- Full G9 offline QA 1216/1216
- Legacy voice 9/9
- Desktop build PASS (old CS0649 allowed)
- Avatar smoke **902/902 PASS**

## Physical acceptance

Run `.\Start-Capri-Full.cmd` only after automated QA passes.
One Start Gesture approval is still required, with camera/mic described
on the popup. Settings may stay open.

1. With Settings in foreground, start camera once, then show Open Palm
   for **at least 300 ms**. Confirm gesture status ACTIVE, try cursor
   with your configured cursor pose while Settings is still open.
2. Use physical mouse to click Settings and move to File Explorer.
   The gesture process must remain ACTIVE; physical click should
   pause, not stop. Release mouse, show Open Palm >=300 ms and resume.
3. Move physical mouse WITHOUT clicking and confirm camera remains
   ACTIVE; after neutral rearm gesture may move cursor again.
4. Repeat on a nonfullscreen application and borderless fullscreen.
   Exclusive fullscreen software may still reject synthetic Windows
   mouse events and cannot be guaranteed compatible.
5. Choose Shaka in Gesture Control, save, STOP then Start new camera
   session and approve mic. Inspect `MIC shaka → <observed>` status.
   Hold >=300ms to record, speak, release, confirm Capri's existing
   bubble answers. The listening bubble remains text-only and the
   three-button toolbar owns the timer.
6. Verify F12 stops immediately, and no duplicate mic, phantom click,
   drag, scroll or unauthorized camera restart.

If a physical test fails, capture only the fixed status and stop reason.
Do not share camera frames, local files, private text or microphone audio.
Do not merge until the owner confirms both Windows automated and
cross-app + Shaka physical acceptance.


## Additional pre-arm Settings handoff audit

When the Settings window is still open, the user may move/click the
physical mouse BEFORE the camera's cursor gate has completed initial
stability and centered the pointer. The pre-arm observer could mark
`startup_unstable` or a last-moment `manual_pointer_takeover` and
terminate the gesture process. On explicitly consented native Capri
Windows sessions only, these two non-emergency movement conditions now
restart the pre-arm stability observer without issuing mouse input or
revoking the camera session. Repeated movement simply keeps the input
unarmed until the mouse is still again. F12, invalid cursor reads,
session duration, camera and lease failures still fail closed.
Mock/legacy G14 runtime behavior is unchanged.

New fixes have not been executed on the owner's native Windows machine.
