# C16 G23.4 — Isolated Windows pointer movement A/B probe

Date: 2026-11-28
Base: feature/c16-g23-3z-cross-app-handoff-root-cause-audit
Branch: feature/c16-g23-4-isolated-win32-move-ab-probe
Status: implementation committed, owner Windows QA and physical A/B **PENDING**.
This is a **diagnostic experiment**, not a production gesture fix.

## Owner findings, not assumptions

Owner G23.3z screenshot/QA sequence confirms:
- Firefox, Chrome, Edge, WhatsApp app and LINE app respond to gesture cursor
  while Discord, Steam and Ollama desktop app do not.
- Thus fullscreen alone is not a sufficient predictor.
- Discord snapshot: recognized `index_only`, `Map=move`,
  `Gate=handoff R=0/1`, latest `Cause=move_denied Clip=full`, count
  reached 217 in one screenshot and 142 in another.
- A working snapshot: `Pose=index_only Map=move Gate=moving R=1/0`,
  `Moves=365`, last `Cause=button_race Clip=full`.
- Handoff cause is **the most recent event**, not necessarily the
  mechanism active in the very same rendered gate pulse.
- Clip=full is a *sample* at time of handoff and doesn't establish
  whether an app later changes its clip rectangle.
- G23.3z Windows owner QA PASS: 1286/1286 offline; .NET build PASS
  (pre-existing CS0649 warning); avatar smoke 908/908.
- Ollama preload error WinError 10061 in the voice launcher means
  the local Ollama API connection was refused. It is separate from the
  reported inability to move the Windows cursor over Ollama's GUI.

## Why compare Win32 movement backends?

Present Capri production code first tries SetCursorPos for movement.
A limited relative SendInput fallback is attempted only when
SetCursorPos returns FALSE. This means successful SetCursorPos with
an app's missing hover/event-handling, or successful call followed by
OS cursor interference, does not systematically test a SendInput
absolute move with equivalent target coordinates.

Win32 documents that SetCursorPos changes position (subject to
input desktop and ClipCursor) and SendInput inserts synthesized mouse
input into Windows' event stream (subject to UIPI). Neither method
is guaranteed to work for every application, raw input mode, higher
integrity window or protected desktop.

This A/B trial separates whether Windows cursor-position readback
succeeds from whether the foreground application reacts to that move.

## New isolated probe (does NOT run inside Capri)

`python -m satou.control.gesture_win32_move_ab_g234 --probe`

Properties:
- No camera, microphone, AI, clipboard, file scan, screen read,
  window titles, process IDs, network, cloud, OS settings or click.
- Explicit interactive typed confirmation `UJI MOVE G23.4`, refused
  for non-interactive stdin and on non-Windows.
- STOP the active Capri Gesture session first (avoid dual pointer owners).
- After confirmation a 6-second countdown permits Alt+Tab to the
  target app. Don't touch physical mouse after moving focus.
- Each stage moves cursor horizontally by **48px maximum**, at most
  two moves: first via SetCursorPos, then absolute virtual-desktop
  SendInput with MOUSEEVENTF_MOVE/ABSOLUTE/VIRTUALDESK.
- Each stage checks emergency F12, physical button hold, OS cursor
  availability, complete virtual-desktop clip, and unexpected
  pre-injection pointer displacement. No writes to ClipCursor.
- Local result categories only:
  `readback_ok`, `send_failed`, `readback_mismatch`,
  `repositioned_after_move`, or a fixed safety stop.
- The status lines never include HWND, coordinates, application name,
  window contents or chat; no screenshots captured.
- The script intentionally leaves the pointer at its final bounded
  location rather than forcibly overriding physical takeover.
- Readback success alone **does not imply the application handled
  mouse movement/hover**; the owner must observe target UI visually.

## Owner QA: offline first

Run from repo root:

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-4-isolated-win32-move-ab-probe
powershell -ExecutionPolicy Bypass -File .\scripts\g23_4_windows_acceptance.ps1
```

Expected (not yet run on owner's PC):
- G23.4 new offline unit suite: **12/12**.
- G9 unchanged baseline: **1286/1286**, camera OFF, input OFF, cloud OFF.
- S15 mic suite 9/9; .NET Desktop build PASS; avatar smoke **908/908**.
- Acceptance script NEVER launches real mouse movement automatically.

## Manual A/B — no webcam

1. Fully STOP Capri Gesture (F12 or Stop/Release), keep camera OFF.
   Use a benign, non-privileged application; avoid games, elevated
   dialogs, security prompts and anti-cheat-protected windows.
2. Open PowerShell in repo root. Run:
   `python -m satou.control.gesture_win32_move_ab_g234 --probe`.
3. Read the safety prompt, type the exact `UJI MOVE G23.4`, Enter.
4. During the 6-second countdown, use **Alt+Tab** to bring the target
   app to foreground. Keep the physical mouse still.
5. Watch whether cursor moves and whether UI hover responds during
   each step; no clicks are injected. F12 aborts the sequence.
6. Once complete, switch back to PowerShell. Share only two lines:
   `[G23.4] backend=SetCursorPos result=...` and
   `[G23.4] backend=SendInput result=...`.
   Record manual observation (cursor moved yes/no; hover changed yes/no).
7. Repeat in an **already working** application (Firefox/Chrome) as
   a control, then in Discord windowed, Steam windowed, Ollama GUI
   when safe. Do not compare against full-screen anti-cheat games.

## Decision matrix

| Probe result | Interpretation / next action |
| --- | --- |
| SetCursorPos fails, SendInput succeeds and target hover responds | One separately consented G23.4 production A/B backend is justified. Do not switch globally. |
| Both show readback_ok but target hover refuses | Target event routing differs from pointer position. Do NOT assert SendInput is a fix. |
| Both fail readback / send | Verify desktop/input integrity and app confinement, no elevated bypass. |
| Both succeed and hover works, but Capri gesture still re-arms | Investigate handoff gate and physical pointer checks rather than Windows capability. |
| App shows hover success but click fails | Separate SendInput click/scroll/UIPI question; movement A/B cannot answer. |

No automatic escalation, mock driver, DLL injection, raw Win32 window
message forging, ClipCursor override, OS hook bypass, or changes to F12,
per-session consent, drag safety and mic permissions.

## Reference sources

- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-mouseinput
- https://learn.microsoft.com/en-us/windows/win32/inputdev/mouse-input
