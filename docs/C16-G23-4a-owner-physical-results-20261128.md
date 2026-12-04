# C16 G23.4a — Owner's four physical probe runs (28 Nov 2026)

## Source and status

Source: owner-supplied PowerShell transcript `Pasted text(20261128-032444).txt`, followed by owner clarification:
"hasil awal dan terakhir saya pindah jendela terlalu cepat, lalu sisanya tetap di discord hingga uji selesai".

**Do not** treat first and last runs as fixed-foreground Discord controls.
The two middle runs are the only owner-confirmed Discord-stable trials.
The run log does not independently record the actual foreground HWND.

## Grounded results

| Run | Owner-reported window condition | SetCursorPos result / error / point | SendInput result / error / point | Clip |
| --- | --- | --- | --- | --- |
| 1 | Switched too fast; exact app during stages uncertain | send_failed / no_extended_error / origin/origin | readback_ok / none / target/target | full/full for both |
| 2 | Remained in Discord through the full probe | send_failed / no_extended_error / origin/origin | readback_mismatch / none / origin/origin | full/full for both |
| 3 | Remained in Discord through the full probe | send_failed / no_extended_error / origin/origin | readback_mismatch / none / origin/origin | full/full for both |
| 4 | Switched too fast; exact app during stages uncertain | send_failed / no_extended_error / origin/origin | readback_ok / none / target/target | full/full for both |

Automated QA (owner's Windows): 21/21 new G23.4a tests, 12/12 G23.4 baseline tests, 1286/1286 G9 offline gesture cases, .NET build succeeded with pre-existing CS0649, and 908/908 avatar smoke.

## What this establishes

1. In two Discord-stable sessions `SetCursorPos` returned FALSE, with no useful extended error (0 / no_extended_error) and no measured displacement.
2. In those same two runs `SendInput` indicated one event submitted, but neither sampled readback reached the requested target. This does NOT prove whether a short, unobserved transient movement occurred.
3. `ClipCursor` covered the virtual desktop before and after both input stages; this does not rule out desktop context or access-control issues.
4. The two too-fast focus-transition runs cannot serve as Discord success or failure evidence for SendInput. The differing results underline the need to *observe* foreground stability separately before future A/B comparisons.
5. The standalone probe has no camera or G19 gate. That moves primary investigation toward native Windows input conditions, but does not prove that Discord deliberately blocks input nor that Steam/Ollama share the same exact root cause.
6. The existing G23.4a probe has **no foreground identity sampling**. Therefore its cause attribution still depends on the owner's accurate manual focus handling.

## Microsoft documented constraints

- `SetCursorPos` requires WINSTA_WRITEATTRIBUTES on the window station and the current input desktop. Win32 may fail without a meaningful extended error.
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- `SendInput` injects events into the system input stream and has integrity / UIPI restrictions; neither API return nor GetLastError reliably identifies UIPI blocking.
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- `OpenInputDesktop` can provide a handle for access-checking the input desktop in a later read-only diagnostic; the present probe does **not** perform that check.
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-openinputdesktop

## Decision

- **Do not** switch Capri's G19 mouse backend to SendInput based on these results.
- **Do not** lower the takeover tolerance, remove Open Palm rearm, elevate Capri, modify ClipCursor or pursue protected-app bypasses.
- If there is budget for **one more targeted diagnostic**, make it *read-only* and explicitly focus-aware: check whether the same foreground window was active before both input stages, and add a coarse (allowlisted) input-desktop access status; do not record titles, HWND or PIDs.
- A safer interim product decision is to keep continuous gesture mouse as **supported-app-only** while advancing explicit gesture→approved-command actions in Satou/Capri. Mark Discord, Steam and Ollama as currently **unverified/unsupported** for continuous gesture pointer control.
- A UI command via an authorized public app API or accessibility interface is a separate feature with per-action user consent; do not conflate with bypassing app security.

Next owner data, only if requested: one carefully settled Discord-focused run after a visible countdown, with F12 abort available, and a benchmark on a known-working app. Avoid running further uncontrolled repeated mouse injections.
