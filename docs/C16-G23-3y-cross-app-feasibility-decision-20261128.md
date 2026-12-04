# C16 G23.3y — Feasibility review: gesture mouse in Discord, Steam and other windows

Date: 2026-11-28
Scope: Windows 11 / approved Capri G19.3 mapping sessions; no new mouse injection,
no new permission, no code-mode bypass.
Status: engineering assessment based on owner screenshots and code audit;
actual native cross-app behavior remains FAILING / not resolved.

## Grounded owner result

- Screenshots `image(20261127-175047).png` and `image(20261127-175050).png`
  show **ACTIVE** with about 14–15 FPS and camera about 68ms,
  peak capture 360ms, frame drops 51–52.
- Snapshot A: `Pose=open_palm Map=pause Gate=neutral R=1/0 Moves=58`.
  Open Palm reached G19 and rearm state was clear.
- Snapshot B: `Pose=neutral_none Map=pause Gate=handoff R=0/1 Moves=58`.
  A subsequent handoff was pending, no additional accepted cursor move
  between these screenshots.
- They do NOT identify the real handoff trigger, pointer-clamp state,
  physical mouse position, foreground integrity, or whether target UI
  hover/click was received. Screenshots alone cannot prove Discord
  blocks SendInput or establish a permanent Windows limitation.
- User's G23.3y Windows acceptance script PASSED new 13/13 diagnostic tests,
  then FAILED fixed offline runner test
  `test_counts_are_fixed_and_consistent` because the self-test still
  asserted **1272** while G9 manifest expected **1275**. Owner launched
  Capri despite test runner stopping; .NET launch and model preload
  succeeded, but that run is NOT a complete acceptance pass.
- The stale 1272 test assertion was corrected on this branch to 1275.
  The owner must rerun Windows acceptance; do not claim PASS until then.

## Confirmed code architecture

- `GestureWindowsCursor.move` tries `SetCursorPos` first; it only tries
  one guarded bounded relative `SendInput` when SetCursorPos reports
  failure. Successful SetCursorPos but readback constrained/divergent
  does NOT automatically receive this fallback.
- G19 mapped gate reads back Windows pointer position; a deviation over
  6px becomes recoverable `cursor_output_constrained` in native
  Capri sessions. `_input_safe` treats over 6px deviation from its
  expected position as physical pointer takeover.
- On physical button press, pointer takeover, blocked output, or
  constrained output, the owner requires a fresh safe handoff and
  explicit 150ms Open Palm before allowing new OS input. This is by
  design and prevents clicks during ownership uncertainty.
- A `Gate=handoff` pulse reports input suppression and **cannot**
  establish whether the target application would otherwise accept
  the mouse event.
- Camera 14–15 FPS is low enough that hand pose transitions need
  careful observed-frame comparison. Frame gap guard is 700ms:
  a reported 360ms *peak* capture alone does NOT prove a tracking-gap
  policy was triggered.
- G23.3y changed reporting only; it was not a compatibility backend
  replacement. Repeat QA cannot prove hardware functionality.

## External research (not direct proof of this owner's defect)

Microsoft SetCursorPos: cursor clamping by ClipCursor and current input
desktop restrictions:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos

Microsoft SendInput: subject to UIPI; elevated targets can reject lower
integrity input, failure codes cannot conclusively identify UIPI:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput

Microsoft MOUSEINPUT: SendInput can represent relative or absolute
mouse movements. MOUSEEVENTF_VIRTUALDESK is relevant for multimonitor
absolute coordinates; this is a potential alternative backend, NOT a
guaranteed Discord/Steam fix:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-mouseinput

pynput #672: SendInput-generated mouse events reach WH_MOUSE_LL hooks,
while report notes SetCursorPos does not trigger those hooks; this shows
differing event paths, NOT universal hover/click success:
https://github.com/moses-palmer/pynput/issues/672

Open-source virtual mice such as airmouse use webcam / MediaPipe ->
SendInput for Windows; absence of proof of universal Discord support:
https://github.com/Rcidshacker/airmouse

A Steam focus/cursor rendering report in another computer-use stack
shows some cases where pointer merely disappears, but hover/click
still work. This is not Satou and does not identify the same cause:
https://github.com/openai/codex/issues/49175

Windows UI Automation can invoke some exposed accessible controls
without moving the physical cursor; it is per-control, not generic
mouse/game compatibility, and must keep target/permission checks:
https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-uiautomationoverview

## Stop-or-pivot decision

**Do not keep patching the G19/G23 handoff heuristics blindly.**
Pause the claim of universal cursor/click compatibility. Do not merge
this work as accepted until real cross-app input succeeds.

If a single further bounded investigation is worthwhile, the next
task should be **diagnosis, not an injection workaround**:

1. Record only fixed, local, allowlisted handoff trigger category:
   physical_button, physical_displacement, move_denied, readback_clamped,
   app_focus_changed, tracking_gap, owner_stop.
2. Record read-only cursor state classification: expected vs actual
   within 6px, clip rectangle smaller than virtual desktop (yes/no),
   current virtual desktop size availability; no raw positions,
   window titles/process names or camera content. No changes to ClipCursor.
3. Compare **without any physical-mouse interaction after Start**:
   Notepad windowed, Discord windowed, Steam windowed; use Alt+Tab,
   deliberate Open Palm then index_only, compare both INPUT LIVE
   and independent hover response. Test fullscreen separately.
4. If gate is moving and OS readback follows but target hover/click
   fails, then explore a new separately opt-in backend **SendInput
   MOUSEEVENTF_MOVE** with bounded A/B acceptance and F12; do not
   rewrite global cursor handling or grant higher integrity.
5. If target remains incompatible with documented Windows input, mark
   that window mode unsupported. Prefer an app-specific authorized
   UI Automation command for exposed controls, app API/hotkeys, or
   normal physical mouse rather than driver/hardware spoofing.

## Decision thresholds (proposed)

- **Proceed with narrow backend spike** only when handoff does not
  recur immediately and diagnostics show consistent, safe gate output.
- **Stop generic cross-app mouse work** when two independent windowed
  apps cannot be controlled after safe gate and OS readback verification
  in a bounded native A/B test.
- **Retain gesture feature** as optional for supported ordinary desktop
  apps (Notepad/Explorer) if those work, rather than deleting the module.
- **Alternative roadmap:** gestures trigger explicit high-level actions
  (start/stop mic, pause, summon Capri, selected keyboard shortcuts,
  approved UIA invoke) separately from continuous cursor emulation;
  do not auto-enable app-specific actions, cloud, screenshots or
  background process control.
- Keep F12, consent, drag UP fail-closed and current mic permissions.

## Owner reproduction — next if choosing one last investigation

After rerunning fixed G23.3y Windows QA, in a normal window:
- Start consent once.
- Avoid touching physical mouse after starting.
- In empty Notepad: hold Open Palm until `R=1/0`, then `index_only`.
- Alt+Tab to Discord windowed; repeat; then Alt+Tab to Steam windowed.
- Record fixed `INPUT LIVE` before/after, mouse cursor physically
  moved (yes/no), target app hover/click actually responded (yes/no).
- Press F12. No raw logs with sensitive window names, Discord chat
  content or camera/video frames are needed.

The go/no-go decision should be based on these observations,
not on offline test counts or ACTIVE camera status alone.
