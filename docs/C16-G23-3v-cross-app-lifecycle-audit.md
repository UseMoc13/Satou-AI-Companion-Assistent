# C16 G23.3v — Full Cross-Application Gesture Lifecycle Audit

Date: 2026-11-27
Branch: feature/c16-g23-3v-cross-app-lifecycle-audit
Base: feature/c16-g23-3u-discord-bounded-mouse-fallback
Status: code committed; Windows automated tests and real camera acceptance
remain PENDING. No merge to stable/main until owner acceptance.

## Real owner evidence

The owner ran G23.3u after the constructor-mock compatibility hotfix,
`Pasted text(20261127-165724).txt`. Verified:
- G23.3u individual 12/12 PASS; previous suites PASS
- G9 offline QA **1252/1252 PASS**, camera OFF, cursor_moves=0, cloud OFF
- .NET desktop build PASS (only long-standing CS0649 warning)
- Avatar smoke **902/902 PASS**
- Voice + Capri launches normally, including Whisper and Supertonic preload
- Real camera gesture STILL terminates when entering or switching to
  another application, despite prior isolated tests
- IMPORTANT: this particular upload DOES NOT contain the actual real
  camera STOP line or Capri Settings' final `OFF · reason`. Do NOT
  fabricate or assert that the physical event was a particular reason.

Previous owner tests also reported:
- Camera survives Discord in some configurations, but Discord fullscreen
  blocks pointer movement; a Discord screen-share window may not accept
  gesture clicks while adjacent Notepad is controllable.
- Shaka PTT remains owner-confirmed **NOT WORKING, DEFERRED**. No Shaka
  classifier or mapping adjustments in G23.3v.

## Full call-path audit

1. Capri Settings and AvatarForm own explicit Start consent. Normal
   focus switching does not call `CapriGestureProcess.Stop`; closing
   the main AvatarForm, explicit STOP / F12, or a character shutdown does.
2. CapriGestureProcess starts one isolated, consented Python subprocess
   and observes bounded stdout. It never trusts arbitrary child output.
   Its WatchProcessAsync finalizer waits for OS-confirmed process exit
   before clearing the session or allowing another camera.
3. Python `run_g14` owns the camera, capture worker, OpenCV preview
   and per-session exclusive input lease. Genuine F12, user STOP,
   camera reader failure/stall, invalid cursor bounds, owner lease
   loss and failed synthetic mouse-button UP still stop/fail closed.
4. G14 ThreeGestureGate and G19 MappedGestureGate independently check
   native pointer safety at tick start, before cursor movement and
   just before mouse/scroll dispatch.
5. WindowsCursor normal movement is Win32 SetCursorPos; an approved
   G23.3u native session may try ONE bounded relative SendInput MOVE
   packet only after SetCursorPos returns false. Both methods are
   restricted by Windows/app input context.

## Confirmed CODE BUGS addressed (not yet physically attributed)

A. **Successful SetCursorPos with mismatched valid readback**:
   The old `ThreeGestureGate._move` treated a valid OS position >6px
   from the requested target as `cursor_postcheck_failed`; this
   propagated to `_halt`, closing the entire camera session.
   An app may constrain (ClipCursor) or recenter the OS cursor even
   when SetCursorPos reports success. In a native consented Capri
   session, valid-but-divergent readback is now classified as
   `cursor_output_constrained` and produces a paused decision, not
   a terminal stop. Legacy/mock modes still fail closed. Truly invalid
   or unavailable cursor positions still STOP.

B. **Physical mouse/focus takeover between safety checks**:
   When `_input_safe` returned `manual_pointer_takeover` or
   `mouse_button_held` DURING `_move` and not at tick start,
   the old moving-action, cursor-only, scroll and button routes
   could still call `_halt`. These recoverable races now enter the
   existing safe native handoff path through one gate helper.
   Mouse/scroll SendInput *injection failures*, invalid timestamps,
   failed UP, F12, permission loss and other errors still STOP.

C. **Physical click starts during external-pointer rebase**:
   Mouse buttons can change after the top-of-loop check. If a new
   physical press is observed before `resume_after_external_pointer`
   completes, the owner loop waits for physical release instead
   of immediately declaring `pointer_rearm_failed`. Other
   rebase failures remain terminal.

D. **Ambiguous abrupt child exit**:
   `CapriGestureProcess.WatchProcessAsync` used to display
   `OFF · proses selesai` if the child terminated without a
   valid `[C16-G14] stopped: ...` marker. It now displays
   `no_stop_marker_exit_zero`, `no_stop_marker_exit_nonzero`, or
   `no_stop_marker_exit_unknown` (fixed categories only).
   Known reasons remain visible as `OFF · <reason>`, with the
   existing bounded G23.3s `stage` and `kind` when applicable.

## State machine / safety requirements

Native session acceptance still requires the ONE approved
camera/mic dialog and active local lease. A recoverable pointer
problem:
- never creates a new camera session or microphone permission;
- never auto-injects a click/drag/scroll while pointer state is uncertain;
- releases any gesture-synthetic held button (UP only);
- cancels a held gesture-owned microphone recording if applicable;
- reads a valid desktop cursor position as a new baseline;
- requires a deliberate protected Open Palm before resuming OS input;
- does not retry a denied Windows cursor move in the same frame.

New fixed Capri status message:
`Jeda: posisi kursor tidak cocok · Open Palm`
for `[C16-G23V] cursor_output_constrained`.
Existing input-denied and external-pointer pause markers remain.

### Microsoft API constraints (public documentation)

- SetCursorPos may be constrained by the current ClipCursor rectangle;
  it requires the appropriate input desktop:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- SendInput is subject to UIPI and equal-or-lower integrity protection;
  its return values do not uniquely reveal UIPI denial:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput

No forced ClipCursor release, elevation, direct injection into Discord,
window-message click forgery, process access escalation, protected
desktop bypass or anti-cheat circumvention is added. Windows or a
foreground app may still refuse gesture control in fullscreen.
The fix aims to KEEP the approved camera session running safely
without claiming synthetic mouse compatibility that is unverified.

## Added regression tests

New `tests/test_c16_g233v_full_cross_app_audit.py` (10):
- valid Win32 cursor output mismatch paused in native Capri
- same mismatch still STOP in unmanaged/legacy mode
- G19 mapped gate uses the same protected policy
- invalid out-of-screen Win32 readback still STOP
- physical click and cursor takeover mid-frame pause
- generic injection failure still STOP
- F12 still STOP
- failed synthetic UP still STOP
- safe pointer rebase unarmed until neutral rearm

G9 total target **1262/1262**.
Legacy microphone owner tests still 9/9.
No .NET smoke checks added; target remains **902/902**.

## Owner Windows QA

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3v-cross-app-lifecycle-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3v_windows_acceptance.ps1
git status --short --branch
```

Expected and NOT YET verified:
- G23.3v 10/10 synthetic
- G9 offline 1262/1262, camera OFF, cursor_moves=0, cloud OFF
- Legacy Mic 9/9
- Native Windows desktop build PASS, pre-existing CS0649 permitted
- Avatar smoke 902/902

## Focused physical acceptance — no Shaka testing

1. Start `.\Start-Capri-Full.cmd` from owner Windows. Confirm
   camera/mic consent explicitly in the single Start popup.
2. With Capri Settings open, verify gesture cursor interaction.
3. Switch to Notepad / File Explorer / Discord one at a time.
   First change focus only, then physically click to change focus,
   then try a deliberate Open Palm >=300ms before movement.
4. If cursor movement is rejected/clipped, the camera should remain
   ACTIVE and show one of the bounded pause diagnostics, not STOP.
   After returning to Notepad, Open Palm re-arms safely.
5. Confirm F12 immediately stops the session and releases any holds.
6. If the process still exits, send ONLY the exact Capri Settings
   `OFF · <reason> [stage=...] [kind=...]` string, and whether the
   preview stopped updating or was only hidden. No private screenshots,
   chat content, camera frames, mic audio, file paths or window titles.
7. Distinguish camera survival from actual target-app input support.
   If Discord rejects both native documented Windows input methods,
   mark its fullscreen/click behavior unsupported rather than
   repeatedly weakening fail-closed controls.

Do not declare G23.3v stable based only on offline tests. Shaka PTT
stays deferred/untouched.
