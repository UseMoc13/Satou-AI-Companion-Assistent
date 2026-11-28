# C16 G23.4 — Owner Windows A/B results, 28 November 2026

Status: real owner tests completed for three runs; **root cause unresolved**.
Source: attached PowerShell transcript 20261128-031057 and owner clarification in conversation.
Branch: feature/c16-g23-4-isolated-win32-move-ab-probe.

## Critical correction: which foreground window each run used

| Run | Foreground during probe | SetCursorPos | SendInput absolute |
| --- | --- | --- | --- |
| 1 | PowerShell; owner had not switched windows | readback_ok | readback_ok |
| 2 | Discord desktop window | send_failed | readback_mismatch |
| 3 | Discord desktop window | send_failed | readback_mismatch |

The G23.4 standalone probe requires no camera/gesture mapping/gate, and its two input backends were tested separately from Capri.
Owner Windows automated acceptance also completed: 12/12 G23.4 unit tests, G9 1286/1286, .NET Desktop build succeeded with pre-existing warning CS0649, avatar smoke 908/908.

## Interpretation — bounded and factual

- Windows accepted *and confirmed* both 48px movement methods while PowerShell was foreground.
- Two repeat Discord-focus tests failed identically using both methods.
- `send_failed` for SetCursorPos means the Win32 API returned FALSE, not that the application explicitly rejected it.
- `readback_mismatch` for SendInput means the event was submitted but the immediate Windows cursor readback differed by more than the probe tolerance. It DOES NOT demonstrate whether the pointer never moved, was redirected/clamped, or was moved back before the readback.
- Previous G23.3z snapshot `Clip=full` was sampled at handoff time and does not establish the clip status at either later A/B sample.
- No evidence that swapping the production gesture backend to SendInput would fix Discord, Steam or Ollama. Do NOT merge such a change on this basis.
- The evidence favors a foreground-dependent native input condition over camera, mapping, or fullscreen alone, but does not attribute malicious blocking or a particular Discord API behavior.

## Next bounded investigation (G23.4a proposal, not implemented)

- Extend the **standalone probe only** to report, locally and with strict fixed categories:
  1. `GetLastError` category captured immediately when SetCursorPos fails (including unknown/no error);
  2. cursor behavior at start / immediate readback / bounded delayed readback: stayed, moved toward target, at target, snapped back, other; do not print raw pixels;
  3. fresh `GetClipCursor` category for each stage, so the clip state is scoped to the actual backend test, not prior session status;
  4. optionally, read-only input desktop access / integrity-level categories where available; unknown should remain unknown.
- No auto clicks, pointer reposition retry, privilege escalation, ClipCursor change, DLL/hooks or driver injection; retain F12 and one-off explicit consent.
- Repeat once with PowerShell foreground and Discord windowed foreground, preferably with no gesture owner running. The experiment must not scan user applications or expose app titles.

## Stop / pivot

Do not add SendInput MOVE to Capri G19 by default after these results.
If independent Win32 probes show input remains blocked or cursor warped
only with certain windows and there is no safe documented user-mode fix,
retain gesture mouse for supported apps and pivot unsupported apps to
explicit opt-in app commands / supported accessibility APIs.

Reference:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getclipcursor
