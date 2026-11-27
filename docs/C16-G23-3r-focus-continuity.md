# C16 G23.3r — Focus-only continuation; Shaka deferred

Date: 2026-11-27
Branch: feature/c16-g23-3r-focus-continuity-stop-diagnostics
Base: feature/c16-g23-3q-cross-app-continuity
Status: implemented, native Windows QA and cross-app acceptance PENDING.

## Verified owner log (Pasted text(20261127-161901).txt)

- G23.3q new tests: 6/6 PASS
- Full offline gesture QA: **1222/1222 PASS**, camera OFF,
  cursor_moves=0, cloud OFF
- .NET production desktop build PASS (old CS0649 only)
- Avatar smoke **902/902 PASS**
- Real webcam: Shaka Push-to-Talk **FAILED** again.
- Real webcam: switching Settings/app focus pauses cursor until
  Open Palm; in Discord and other windows Open Palm sometimes
  causes the gesture session to STOP although camera preview
  may remain visible briefly.

The green synthetic suite does NOT demonstrate cross-application
hardware acceptance.

## Final Shaka decision — CLOSED, NO MORE CHANGES

User explicitly requested to skip further attempts. Record
**SHAKA PTT — NOT WORKING ON OWNER CAMERA; DEFERRED INDEFINITELY**.
Do NOT lower thumb thresholds, rename the gesture, add other Shaka
heuristics, or ask for repeated Shaka experiments. Other
working finger poses remain usable in Gesture Control. The Shaka
option is retained for backward compatibility but should not be
recommended as the default microphone trigger.

## Confirmed logic issue targeted

G23.3o and G23.3q previously equated ANY change in the native
GetForegroundWindow identity with a physical pointer takeover:
it set `external_mouse_handoff=True` on focus alone.

This meant even an authorized gesture click selecting a window,
switching Settings, normal Alt+Tab, or preview focus change
forced cursor rebase and an extra Open Palm before pointer input
could resume, irrespective of whether the pointer was actually
moved manually.

**G23.3r makes focus observation read-only.** It reports only
the fixed `app_focus_changed` status; it never changes ownership
of the camera session or sets an external pointer handoff.
The unchanged physical-button and actual cursor-displacement
guards are now the only triggers for the safe rebase + Open Palm
procedure (in addition to explicit STOP/F12/camera failures).
Focusing another window alone should NOT require Open Palm.

On a physical manual mouse click/drag into another app, the
native authorized G23.3q gate already returns
`paused/external_pointer_handoff`, releases gesture-owned synthetic
button holds, re-bases the pointer and requires a deliberate Open Palm.
These safeguards remain in force. A physical pointer takeover is
not the same as a mere foreground change.

The old `SettingsForm.FormClosing` only closes mapping dropdown
popups. Actual `gestureProcess.RequestShutdown` belongs to closing
the main `AvatarForm`, an explicit Stop/character switch, not to
normal Settings close. If the owner still sees a stop after focus
changes, the final Capri status `OFF · <fixed_stop_reason>`
(from the existing `[C16-G14] stopped: ...` native child message)
is REQUIRED evidence before further safety-policy changes.

## Changed code

- satou/control/gesture_runtime_g14.py: stop disarming on focus-only event
- satou/control/gesture_focus_observer_g233r.py:
  pure, side-effect-free HWND identity comparison; no HWNDs logged
- tests/test_c16_g233r_focus_continuity.py:
  6 synthetic checks for identity observations and real mapping gate
  focus-only vs physical cursor-takeover neutral rearm
- G9 fixed suite target **1228/1228**
- Windows single-command acceptance:
  `scripts/g23_3r_windows_acceptance.ps1`

No changes to microphone consent, F9/manual microphone, Stop/F12,
gesture mapping, Shaka classifier, bubble styling, camera stream,
memory, cloud, input escalation, or settings stored on disk.

## Run automated Windows QA

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3r-focus-continuity-stop-diagnostics
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3r_windows_acceptance.ps1
git status --short --branch
```

Expected (NOT YET owner-verified):
- G23.3r 6/6
- G9 1228/1228, camera OFF, cursor_moves=0, cloud OFF
- S15 legacy mic 9/9
- Desktop .NET build success
- Avatar smoke 902/902

## Physical test: no more Shaka testing

Launch `.\Start-Capri-Full.cmd`, Start Gesture with one
explicit consent. Use a known-working mic pose if needed.

1. Start in desktop. Test cursor normally.
2. Switch foreground to Settings by keyboard without manually
   moving the pointer. Re-open/close Settings and switch to Notepad
   and Discord. Camera should remain ACTIVE and cursor should not
   require a new Open Palm *solely because focus changed*.
3. If you physically click or move the mouse, input can pause.
   Release buttons and show Open Palm 150–300ms to rearm, then
   resume mouse gesture. Camera should remain ACTIVE.
4. Test one normal application then a borderless fullscreen window.
   F12 and explicit STOP must still work. Exclusive fullscreen
   may reject injected input and is not guaranteed.
5. If Open Palm still terminates the camera/process, record the
   status exactly, especially `OFF · <reason>`. The relevant
   fixed stop reasons include `mouse_button_held`,
   `manual_pointer_takeover`, `pointer_rearm_failed`,
   `cursor_position_unavailable`, `preview_cleanup_failed`,
   `operator_stop` and `session_runtime_failed`. Do not
   assume which one without observation.
6. Do not share webcam frames, microphone audio, private transcripts,
   window titles, files, or credentials. Fixed status strings suffice.

The branch must NOT be merged or called stable until owner native
Windows cross-app acceptance is confirmed.
