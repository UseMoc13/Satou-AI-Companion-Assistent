# C16 G23.3z — Cross-application pointer handoff root-cause audit

Date: 2026-11-28
Base: feature/c16-g23-3y-rearm-observed-pose-diagnostics
Branch: feature/c16-g23-3z-cross-app-handoff-root-cause-audit
Status: committed investigation increment; **native Windows acceptance and
actual Discord/Steam gesture control remain pending**. No main merge.

## Why this increment

G23.3y Windows owner QA passed 1275/1275 offline tests,
.NET build (existing CS0649 warning) and 903/903 avatar smoke.
Earlier owner screenshots had one sampled Open Palm state
`Pose=open_palm Gate=neutral R=1/0 Moves=58` followed by a
`Pose=neutral_none Gate=handoff R=0/1 Moves=58` snapshot.

The camera staying ACTIVE and `Moves` remaining unchanged cannot
identify a Windows denial. The old status did not report which
handoff event triggered a new protected Open Palm requirement.

## Changes: status-only, never a bypass

- Python `gesture_handoff_diagnostics_g233z.py` supplies a strict
  allowlist of cause names and coarse `ClipCursor` classifications.
- `GestureWindowsCursor.clip_status()` reads `GetClipCursor` plus
  virtual-desktop `GetSystemMetrics`; only `full`, `restricted` or
  `unknown` is exposed, never coordinates. It never calls ClipCursor,
  SetCursorPos, SendInput or changes foreground focus.
- Native cross-app owner loop emits a fixed
  `[C16-G23Z] cause=... clip=... count=N` token only upon a
  recognized **handoff event**. No arbitrary exception text, window
  titles, process IDs, mouse coordinates, screen contents or media.
- CapriGestureProcess validates the **entire** token using strict regex
  and shows the latest cause/clip/count on a separate line under
  the INPUT LIVE pose/gate status. Status has no control authority.
- F12, owner session consent/lease, physical buttons, failed synthetic
  button UP, foreground checks, existing rearm duration and cursor
  injection behavior are unchanged.
- Reset the status for each new session; the latest event remains
  visible in the **current** session after it occurs. Count is
  session-local and saturates at 999999; it is not a Windows rate.
- G9 offline suite: added 11 synthetic checks, expected **1286/1286**.
  WinForms avatar smoke: 5 new strict-parser checks, expected **908/908**.
  These are owner QA targets, not verified native test outcomes.

## How to interpret live output

Example:

```text
INPUT LIVE | Pose=neutral_none Map=pause Gate=handoff R=0/1 Moves=58
HANDOFF | Cause=output_constrained Clip=restricted Count=3
```

The second line is the **last known handoff event**, not necessarily
an event that occurred in the very latest 1.5-second gate pulse.

| Cause | Meaning |
| --- | --- |
| `physical_button` | OS reported a pressed physical mouse button at the owner-loop guard |
| `button_race` | Mouse was pressed while the camera frame was being processed |
| `physical_displacement` | Observed OS pointer was over 6px from the expected reference; could be human movement OR app/OS warp |
| `move_denied` | Gate could not get confirmed cursor movement after the normal Win32 output path |
| `output_constrained` | SetCursorPos reported success but readback diverged beyond the 6px guard |
| `gate_handoff` | Gate detected a recoverable external pointer handoff inside its own input guard |

`Clip=restricted`: GetClipCursor returned a rectangle that does not
cover the whole virtual desktop. This is compatible with a target app
confining the cursor but DOES NOT prove Discord is the owner.

`Clip=full`: the reported clipping region covers the whole virtual
desktop. This does not prove injection will succeed or the app processes
synthetic mouse events.

`Clip=unknown`: native query unavailable/failed or reported invalid
geometry; no inference about target-app behavior is justified.

If the cause count increases each time the user attempts a moving
pose and returns to `R=0/1`, report the sequence; do not change the
6px pointer safety guard without knowing whether the OS cursor is
being warped or the user took control. If `Gate=moving` and `Moves`
increase but hover/click fails, investigate target event routing with
an isolated, separately approved backend experiment.

## Native owner acceptance

Run in the repository root on Windows, after stopping any old Capri
process:

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3z-cross-app-handoff-root-cause-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3z_windows_acceptance.ps1
.\Start-Capri-Full.cmd
```

Expected: new G23.3z suite 11/11, G9 1286/1286, voice 9/9,
.NET desktop build PASS (old CS0649 warning allowed), avatar smoke
908/908. Actual Windows result must be owner-reported before accepted.

Physical comparison after clicking explicit Start Gesture:
1. In empty Notepad (windowed), hold Open Palm to `R=1/0`, then
   the enabled cursor pose. Confirm physical cursor and `Moves`.
2. Alt+Tab to Discord **windowed**; do not touch physical mouse after
   Start if possible. Repeat Open Palm and the same move pose.
3. Capture the two fixed lines `INPUT LIVE` and `HANDOFF`, whether
   physical OS pointer moved, and whether hover/click worked.
4. Repeat in Steam windowed. Treat fullscreen separately.
5. Check emergency F12 releases all holds and stops the session.
6. Avoid sharing Discord conversations, process/window titles,
   camera image, files or microphone audio. Use only fixed status.
7. If no new HANDOFF line appears, record that explicitly: absence
   of an event differs from `Clip=unknown`.

## Decision boundary

Do not automatically switch to a new SendInput movement backend,
disable pointer takeover, alter ClipCursor, run elevated, or use
anti-cheat bypass. The next optional G23.4 experiment may compare
SendInput MOUSEEVENTF_MOVE in a *separately approved*, bounded A/B
trial only when the cause and clip results justify it. Notepad,
Discord and Steam acceptance remains unverified for this milestone.

Microsoft Win32 references:
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getclipcursor
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getsystemmetrics
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
