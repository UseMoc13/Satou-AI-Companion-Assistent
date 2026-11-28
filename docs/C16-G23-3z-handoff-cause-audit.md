# C16 G23.3z — Read-only handoff cause audit (go/no-go evidence)

Date: 2026-11-28
Base: feature/c16-g23-3y-rearm-observed-pose-diagnostics
Branch: feature/c16-g23-3z-handoff-cause-audit
Status: committed for owner Windows acceptance. Camera/real input STILL UNVERIFIED.
Do not merge into main as a Discord/Steam compatibility fix.

## Verified owner baseline (G23.3y)

The owner's uploaded Windows log `Pasted text(20261128-011118).txt` shows:
- Python syntax/isolated suites PASS, including 13/13 G23.3w cases;
- G9 offline regression **1275/1275 PASS**, camera OFF, cursor_moves=0, cloud OFF;
- S15 microphone bridge 9/9 PASS;
- .NET Desktop build PASS (pre-existing CS0649 warning);
- avatar smoke **903/903 PASS**.
- This log contains NO physical camera + Discord / Steam acceptance evidence.

Prior screenshots show:
A. `Pose=open_palm Map=pause Gate=neutral R=1/0 Moves=58`;
B. `Pose=neutral_none Map=pause Gate=handoff R=0/1 Moves=58`.
The system reentered a handoff state after a prior successful neutral pose.
The cause is unknown until we capture an actual transition.

## What changes in G23.3z

Only new **read-only, allowlisted** diagnostics. No new movement backend,
gesture rule, click/scroll behavior, permission, camera startup or F12 changes.

1. Native `GestureWindowsCursor.clip_state()` queries `GetClipCursor` and
   the virtual-screen bounds (via `GetSystemMetrics`) without writing
   to `ClipCursor`. It returns only `free`, `limited`, or `unknown`.
2. At actual cross-app handoff events the approved camera runtime emits
   one bounded line:
   `[C16-G23Z] reason=output_constrained clip=limited readback=diverged`
   Fields are strict enums and never expose screen coordinates or
   app identities:
   - reason = physical_button, pointer_displacement, output_rejected,
     output_constrained, gate_handoff
   - clip = free, limited, unknown
   - readback = match, diverged, unknown (same <=6px threshold used by
     the existing input gate)
3. Identical repeated cause events are throttled to <= one per 800ms;
   distinct cause transitions remain visible. The output is local to
   the explicitly approved native Windows session.
4. WinForms validates the whole diagnostic line against a fixed regex
   before showing it UNDER `INPUT LIVE` as:
   `HANDOFF LAST | Cause=output_constrained Clip=limited Readback=diverged`
   `LAST` means historical session event, not current OS state.
5. The input diagnostic label gets additional vertical space; no
   new autorun, extra UI button, cloud call or camera-access path.
6. Synthetic tests add 10 cases for coordinate confinement of
   telemetry, allowlists, errors and the exact six-pixel relation.

## Interpretation — decide before another backend patch

- `physical_button`: owner loop observed a pressed mouse button.
  Physical mice are allowed to take priority; compare physical
  pointer handoff, then deliberately rearm with Open Palm.
- `pointer_displacement` with `readback=diverged`: OS cursor position
  differs from Satou's expectation (>6px). Could be a real mouse, app
  warp, another program, or cursor recentering; not proof of Discord
  blocking input.
- `output_rejected`: native cursor move returned failure or failed
  readback verification. It says nothing about Discord's mouse events.
- `output_constrained` with `clip=limited`: evidence consistent with
  an active cursor confinement rectangle. It does not identify who
  set that rectangle or justify releasing it.
- `output_constrained` with `clip=free`: target mismatch without an
  observed current clip rectangle. Other app repositioning or pointer
  input contexts remain plausible.
- `gate_handoff`: the mapped gate requested a safe pause in a narrow
  race; the specific OS source may remain undetermined.
- `unknown`: read-only API failed or no origin was available; do NOT
  infer failure or authorization from unknown.

`Gate=handoff R=0/1` itself does not prove Discord/Steam refuse mouse
input. `Moves` is a session cumulative count, not a counter of event
delivery to the active app.

## Native Windows acceptance (still pending)

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3z-handoff-cause-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3z_windows_acceptance.ps1
.\Start-Capri-Full.cmd
```

Expected, NOT YET verified:
- New G23.3z Python suite 10/10.
- Offline G9 total **1285/1285**.
- S15 microphone 9/9.
- .NET build PASS (existing CS0649 allowed).
- Avatar smoke **903/903**.

Physical comparison after explicit Start confirmation:
1. Keep Discord *windowed*, Notepad *windowed*. Avoid physical mouse
   after session start; use Alt+Tab to switch.
2. On Notepad: Open Palm 1–2 seconds then enabled cursor pose
   (e.g. index_only); verify physical cursor moves.
3. Switch to Discord: repeat Open Palm then enabled cursor pose. If it
   stalls, capture exactly both `INPUT LIVE` and `HANDOFF LAST`.
4. Repeat for Steam windowed; test full screen separately only after
   windowed. Do not send screenshot of private chat, camera or other
   personal content.
5. Check whether the real OS pointer moves, whether target hover
   responds, and whether click responds (separate observations).
6. F12 always stops; no driver/elevation/ClipCursor override.

## Go/no-go

- **Gate remains handoff:** fix the proven cause before adding input
  methods. A SendInput backend cannot solve gate suppression.
- **Gate=moving and Windows pointer changes but target app ignores
  events:** controlled, separately opt-in SendInput MOUSEEVENTF_MOVE A/B
  may be justified; no promise that target will accept.
- **Gate=moving, cursor output clamped/denied:** first characterize
  OS clip, desktop and integrity restrictions. Do NOT override them.
- **Repeat failure despite clean windowed conditions:** stop the
  claim of universal gesture mouse; keep the gesture module for apps
  where it works and consider permissioned high-level app commands.

Sources:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getclipcursor
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput

This document and milestone intentionally do NOT modify Shaka PTT, which
remains user-confirmed not working and deferred.
