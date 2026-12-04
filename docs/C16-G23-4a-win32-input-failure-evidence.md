# C16 G23.4a — Windows input failure evidence, not a production workaround

Date: 2026-11-28
Branch: feature/c16-g23-4a-win32-move-failure-evidence
Base: feature/c16-g23-4-isolated-win32-move-ab-probe
Status: experimental probe and offline tests committed. Windows QA and the
physical Discord result are **PENDING**. Do not merge as a compatibility fix.

## Evidence that led to this task

On 2026-11-28 owner tested the **separate** G23.4 script three times:

| Run | Owner-confirmed active window | SetCursorPos | SendInput |
| --- | --- | --- | --- |
| 1 | PowerShell (did not switch) | readback_ok | readback_ok |
| 2 | Discord (switched window) | send_failed | readback_mismatch |
| 3 | Discord (switched window) | send_failed | readback_mismatch |

Owner had previously confirmed gesture cursor works in browsers
(Firefox, Chrome, Edge), WhatsApp and LINE desktop, but cannot control
Discord, Steam or Ollama GUI. The evidence rules out "fullscreen-only"
as an adequate root-cause explanation. The standalone failure also
shows the issue is **not exclusively camera or gesture recognition**.

Both Win32 backends fail in the Discord-focused probe, so do not
promote SendInput to the production cursor backend without better evidence.

## Scope of new G23.4a probe

`satou/control/gesture_win32_move_evidence_g234a.py` is standalone.
It imports vetted bounding/input helpers from the G23.4 experiment.
It does not modify Capri, the G19 mapping, camera, microphone, chat,
memory, preferences, process/window state, OS security, or Win32 clip.

New categories captured **independently for each backend stage**:

- `error=access_denied|invalid_handle|invalid_parameter|memory|busy|
  no_extended_error|other|none`
  is captured via `ctypes.get_last_error()` immediately after an
  unsuccessful `SetCursorPos` or `SendInput` call. An error code
  cannot by itself establish the presence or absence of UIPI.
  `none` means the backend's submit call succeeded; it is NOT proof
  that Windows/app applied the movement.
- `clip=full/restricted/unknown` before **and after** the stage
  is read via GetClipCursor and virtual desktop metrics, without
  exposing the actual rectangle. The old G23.3z clip value was from a
  different session event and must not be treated as current.
- `point=origin/target/other/unavailable` immediately after the API
  call and after a bounded ~240ms delay. It answers whether an observed
  position reached the target, stayed at the start, later returned, or
  moved elsewhere. It does not identify the entity that moved it.
  A tolerance of 6 pixels is used for each comparison.
- `result=send_failed/readback_mismatch/repositioned_after_move/
  readback_ok` keeps the earlier limited diagnostic semantics, plus
  fixed safe stop categories.

Example **illustration only**, NOT a real Discord result:

```text
[G23.4a] backend=SetCursorPos result=send_failed error=access_denied clip=full/full point=origin/origin
[G23.4a] backend=SendInput result=readback_mismatch error=none clip=full/full point=origin/origin
```

The console prints no raw LastError values, cursor coordinates,
foreground app title/HWND, computer path, chat, camera frame or audio.
All status labels are fixed allowlists.

## Safety invariants

- Only runs with `--probe` from a **Windows interactive terminal**,
  following exact user-typed `UJI MOVE G23.4A` consent.
- Requires all physical mouse buttons and F12 released; F12 emergency
  abort is polled during the countdown, stage and inter-stage sleep.
- Each of two methods sends **at most one** horizontal move of <=48px:
  SetCursorPos then SendInput absolute MOUSEEVENTF_MOVE/VIRTUALDESK.
- No click, button hold/release, keyboard injection, wheel, auto
  retry, background timer, driver, DLL/window-message injection,
  elevation or ClipCursor modification.
- Checks pointer ownership before injection and refuses when clip is
  restricted/unknown. An unknown/invalid desktop blocks movement.
- Both stages are isolated; never activate Capri live gesture at
  the same time. Stop Capri Gesture via F12/Stop before the probe.
- Avoid elevated applications, UAC, anti-cheat games or secure screens.
- Offline QA never invokes any actual mouse actions.

## Run tests first (repo root)

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-4a-win32-move-failure-evidence
powershell -ExecutionPolicy Bypass -File .\scripts\g23_4a_windows_acceptance.ps1
```

Targets, not verified results:
- New G23.4a simulation suite: **21/21**.
- G23.4 baseline new suite: 12/12.
- G9 existing offline suite: **1286/1286** (unchanged).
- .NET desktop build PASS (existing CS0649 warning acceptable).
- Avatar smoke **908/908** (unchanged).
- Script never executes the physical A/B probe.

## Manual evidence trial after offline QA

After STOPPING the Capri gesture session:

```powershell
python -m satou.control.gesture_win32_move_evidence_g234a --probe
```

1. Type `UJI MOVE G23.4A` exactly and press Enter.
2. Alt+Tab to PowerShell or a normal benign foreground app during the
   6-second countdown. Keep the physical mouse still.
3. Let it execute the SetCursorPos step and the SendInput step.
   You may press F12 to cancel immediately.
4. Return to terminal and copy ONLY the two `[G23.4a] backend=`
   lines. Observe separately whether the OS cursor visibly moved
   and whether the target app reacted to hover.
5. Repeat in **Discord windowed** and then optionally Steam or Ollama
   normal window; do not run elevated or against anti-cheat game
   windows. Keep session and display configuration unchanged.

## Interpretation and decision

- `send_failed error=access_denied point=origin/origin`:
  the Win32 call failed and cursor remained near its origin;
  investigate input-desktop/access context; not proof of Discord
  actively rejecting it.
- `readback_mismatch point=origin/origin`:
  submission was reported successful but no sustained pointer movement
  was read at either sample; swapping to this SendInput backend is
  NOT a demonstrated fix.
- `point=target/origin`:
  it reached target then returned by the delayed readback; investigate
  an external re-centering/repositioning agent before changing gate.
- `clip=restricted`: the OS cursor was confined at one sampled
  moment, not proof of which application owns the restriction.
- `point=target/target` but no hover reaction:
  the cursor position changed, but app event handling remains an
  independent problem (do not claim universal compatibility).

If both methods remain unavailable under Discord with full clip,
the cost-benefit case for further general-purpose mouse work is weak.
Preserve working gesture use in supported applications and pivot
unsupported apps toward explicit user-approved app actions or
accessibility APIs; never attempt privilege escalation or anti-cheat
bypass.

## References

- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getclipcursor
- https://docs.python.org/3/library/ctypes.html
