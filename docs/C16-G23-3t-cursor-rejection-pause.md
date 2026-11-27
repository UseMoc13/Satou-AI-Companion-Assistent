# C16 G23.3t — Windows SetCursorPos rejection must not kill camera

Date: 2026-11-27
Base: feature/c16-g23-3s-discord-stop-audit
Branch: feature/c16-g23-3t-cursor-move-rejection-pause
Status: committed; Windows automated QA and Discord physical acceptance PENDING.

## Owner evidence: Pasted text(20261127-163429).txt and screenshot

- G23.3s offline 1234/1234 PASS, .NET production desktop build PASS,
  and avatar smoke 902/902 PASS. Existing CS0649 warning only.
- The screenshot of Settings > Gesture Control immediately after
  opening Discord shows the precise STOP reason:
  **`OFF · cursor_move_failed`**, with 1 earlier movement and no
  reported click/scroll/drag.
- This is not evidence of generic Open Palm detection failure or
  a missing mic session. It is a rejected Win32 `SetCursorPos`
  invoked by the gesture cursor output backend.
- Opening and switching ordinary Settings/Notepad windows is already
  owner-verified as working on G23.3r. Preserve it.
- Shaka Hold-to-Talk remains OWNER-CONFIRMED NOT WORKING and DEFERRED.
  This milestone does NOT touch Shaka or ask for further Shaka tests.

## Root cause & design

The existing `ThreeGestureGate._move` calls
`GestureWindowsCursor.move` (ultimately Win32 `SetCursorPos`).
When Windows refuses the requested move, `_move` returns the
constant `cursor_move_failed`; both G19 mapped and G14 unmapped
callers previously passed this into `_halt`, closing the entire
camera session. This is too severe for an external application that
does not accept pointer repositioning (e.g. an app with temporary
cursor capture).

G23.3t handles exactly the `cursor_move_failed` return at the four
caller sites (mapped cursor-only, mapped moving-action, G14 move-only,
G14 moving-action). Only if `external_handoff_enabled` is TRUE,
which the managed G23.3q native Capri Windows owner loop enables
after explicit session permission, it:
1. Releases any gesture-synthetic mouse hold via UP-only, and
   fails closed if release cannot be confirmed.
2. Marks the gate temporarily unarmed and clears motion anchors.
3. Returns `paused/cursor_output_blocked` instead of the terminal
   `stopped/cursor_move_failed`.
4. The owner loop cancels a gesture microphone hold if necessary,
   requests pointer rebase through the existing checked recovery
   mechanism, and requires protected Open Palm before re-arm.
5. Emits a bounded fixed marker `[C16-G23T] cursor_output_blocked`,
   shown in Gesture Control status as:
   `Jeda: Windows menolak gerak kursor · Open Palm`.

This does **not** assert that pointer control works inside Discord,
full-screen games, raw-input/anti-cheat apps, UAC/secure desktops or
elevated windows. If SetCursorPos remains blocked the cursor will
not move there; it also will not cause repeated OS input on the
same frame. The owner session and camera remain active, and returning
to an application that allows input should re-arm after Open Palm.

### Do not weaken other safeguards

- A move accepted by Windows but with invalid readback still
  triggers the existing `cursor_postcheck_failed`.
- F12 and explicit STOP remain immediate.
- Invalid OS cursor state, input lock/lease loss, failed synthetic
  UP, camera stalls, session timeout, untrusted mapping actions
  and Win32 button injection failures remain fail-closed.
- Old mock/unmanaged sessions do not opt in and still stop on
  `cursor_move_failed`.
- No screen read, app/window title, camera images, microphone data,
  cloud requests or private text are added.
- Mic consent, manual F9 and mapping settings remain unchanged.

## Automated QA — native Windows owner

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3t-cursor-move-rejection-pause
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3t_windows_acceptance.ps1
```

Expected, NOT YET owner verified:
- G23.3t synthetic 6/6, older G23.3s 6/6
- Full G9 offline **1240/1240** (camera OFF, cursor_moves 0, cloud OFF)
- Legacy mic voice bridge 9/9
- Desktop .NET build PASS (old warning CS0649 permitted)
- Avatar smoke **902/902**

## Real-world acceptance: ONE Discord comparison

Launch `.\Start-Capri-Full.cmd` and use the existing explicit Start
Gesture consent. Test normal Settings/Notepad first (regression guard),
then open Discord.

- If Discord refuses cursor moves, Gesture Control should remain
  **ACTIVE** and show `Jeda: Windows menolak gerak kursor · Open Palm`
  rather than turning OFF due to `cursor_move_failed`.
- Return to Notepad, release physical mouse button and show Open Palm
  at least 300ms; then try gesture cursor again.
- F12 must still STOP. No phantom click/drag/scroll during the rejected
  cursor frame. No auto-retry loop while the same gesture pose remains
  held; an explicit neutral pose is required.
- If status becomes OFF with a different bounded reason, report that
  exact reason. Do not claim Discord input compatibility yet.
- No Shaka tests required or desired; it remains deferred.

Do not merge into main or treat the milestone as stable until the
owner's Windows QA and camera acceptance complete.
