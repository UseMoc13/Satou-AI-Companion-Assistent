# C16 G23.4b — FINAL Windows foreground & input-desktop audit

Date: 2026-11-28
Branch: feature/c16-g23-4b-final-foreground-desktop-audit
Base: feature/c16-g23-4a-win32-move-failure-evidence
Status: isolated diagnostic committed; owner native QA and physical
Discord test **PENDING**. No production cursor backend changes.

## Decision context: prior physical G23.4a findings

Owner explicitly clarified four G23.4a runs: first and last switched
windows too quickly, whereas runs 2–3 stayed in Discord until completion.
The **stable-Discord runs** both recorded:

```text
[G23.4a] backend=SetCursorPos result=send_failed error=no_extended_error clip=full/full point=origin/origin
[G23.4a] backend=SendInput result=readback_mismatch error=none clip=full/full point=origin/origin
```

This does not demonstrate that Discord intentionally blocks the calls.
It proves the two tested native input methods could not establish
confirmed pointer movement under the reported Discord-focused condition.
Both methods worked earlier with PowerShell foreground (G23.4).
Full-screen alone is not a sufficient hypothesis: Firefox/Chrome/Edge,
WhatsApp and LINE accept gesture, but Discord/Steam/Ollama do not.

## G23.4b changes

A new standalone script `gesture_win32_foreground_desktop_g234b.py`
does **not** run inside Capri or when launching voice/chat.

- Requires an interactive Windows terminal, exact typed
  `UJI FINAL G23.4B` consent, and explicit `--probe`.
- After a 6-second Alt+Tab countdown it observes the **same non-null**
  foreground HWND in **three more samples across ~1.05 seconds**.
  It compares handles internally; no title, PID or HWND is exported.
- Immediately before each method, after its immediate cursor readback,
  and after its delayed readback, checks the foreground still matches
  the originally settled window. If focus changed, the report contains
  `result=foreground_changed` and the experiment **stops without a
  second injection**. It cannot detect every transient focus switch
  between sampling instants.
- Read-only `GetProcessWindowStation`, `GetThreadDesktop`,
  `OpenInputDesktop(0, False, DESKTOP_READOBJECTS)`, and
  `GetUserObjectInformationW(UOI_NAME)` compare current thread
  desktop name vs input desktop name **inside the process**.
  Only `input_desktop=same|different|unknown` and
  `window_station=present|unknown` are printed.
  The input desktop handle is always closed via `CloseDesktop`.
  The thread's existing desktop is never switched or closed.
- A desktop other than `same`, unknown station, unstable focus,
  invalid cursor reading, restricted clip, physical button or F12
  blocks input. Does not alter desktop permissions or ClipCursor.
- Uses the existing G23.4a two-method comparison *only after* this
  extra read-only preflight. At most **one move of <=48px each**
  via SetCursorPos and absolute SendInput MOVE, with no clicks, drag,
  scroll, keyboard injection, focus manipulation, elevation, retry,
  secure desktop access or anti-cheat bypass.
- Captures the same fixed `GetLastError`, clip and readback
  classifications as G23.4a. Never prints cursor coordinates,
  process or desktop names, window titles, chat content or frames.
- Read-only availability is NOT a claim to have tested
  WINSTA_WRITEATTRIBUTES (write access), process integrity, UIPI,
  or special app event hooks. This probe deliberately does not
  request write privileges or change desktop state.

## Offline Windows QA first

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-4b-final-foreground-desktop-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_4b_windows_acceptance.ps1
```

Targets (NOT yet owner-verified):
- G23.4b: 24/24 new synthetic cases.
- G23.4a: 21/21 unchanged tests.
- G23.4: 12/12 unchanged tests.
- G9: 1286/1286 existing offline gesture regression, camera OFF.
- .NET Desktop build PASS (existing CS0649 warning acceptable).
- Avatar smoke 908/908.
- The script never runs the physical probe automatically.

## One final physical A/B, then stop investigating generic mouse

**First STOP Capri Gesture** (F12 or Stop/Release).
Test ONLY normal user-level windows and avoid security dialogs, elevated
apps, games with anti-cheat or additional gesture/mouse controllers.

```powershell
python -m satou.control.gesture_win32_foreground_desktop_g234b --probe
```

1. Type `UJI FINAL G23.4B`, Enter. Start with a known-working
   window (Notepad, Firefox or PowerShell) as control.
2. Alt+Tab within 6 seconds; **remain in that target window** for the
   entire countdown + settling + TWO movement stages. Do not switch
   back to PowerShell until you have allowed the probe to finish.
   F12 stops the probe at any time.
3. Observe separately whether cursor moved and a hover response
   occurred; this tool does not click.
4. Return to PowerShell only after both moves; copy these bounded
   lines and the observed results:
   `[G23.4b] focus=... input_desktop=... window_station=...`
   `[G23.4b] backend=SetCursorPos ...`
   `[G23.4b] backend=SendInput ...`
5. Repeat once with Discord windowed, same stable steps.
   A new experiment against Steam/Ollama is optional, NOT necessary
   to decide whether to stop generic mouse compatibility work.

Example format ONLY, NOT a real observed result:

```text
[G23.4b] focus=stable input_desktop=same window_station=present
[G23.4b] backend=SetCursorPos result=send_failed error=no_extended_error clip=full/full point=origin/origin
[G23.4b] backend=SendInput result=readback_mismatch error=none clip=full/full point=origin/origin
```

If it stops at the focus or desktop preflight, **do not** force or
bypass it; preserve the stop reason as evidence. If it changes
foreground mid-run, **do not** treat those mouse backend results as
a controlled Discord run.

## Final go / no-go rule

- **Go** only if verified stable focus + same input desktop are present
  and a specific backend produces confirmed movement AND the app
  visibly responds to hover. Then consider a new independent opt-in
  production A/B branch, not automatic integration.
- **Stop universal mouse** if Discord with stable foreground and same
  input desktop continues showing `SetCursorPos send_failed` and
  `SendInput readback_mismatch` with `origin/origin`, despite
  the positive working-window control. Mark this configuration
  unsupported for continuous pointer emulation. Do NOT keep changing
  motion smoothing, gesture mappings, rearm thresholds, Win32 retry
  schedules or privilege level without new evidence.
- If input-desktop is different/unknown, do not assert an app-specific
  rejection. Investigate benign Windows session context separately,
  or stop as unsupported without attempting privilege escalation.
- If an OS pointer moves but the app does not hover, treat as a
  separate app event acceptance issue; the same probe cannot prove
  whether clicks/wheels work.
- Preserve gesture motion in supported apps; next product roadmap is
  gesture -> approved explicit Capri actions / app APIs or ordinary
  Windows UI Automation when controls expose accessibility interfaces.
  No driver spoofing, protected-app bypass, DLL injection or app
  privilege escalation.

## References
- Microsoft SetCursorPos:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- Microsoft OpenInputDesktop:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-openinputdesktop
- Microsoft GetUserObjectInformationW:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getuserobjectinformationw
- Microsoft GetForegroundWindow:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getforegroundwindow
- Microsoft SendInput:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
