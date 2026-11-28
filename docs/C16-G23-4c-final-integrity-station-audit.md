# Satou C16 G23.4c — Final integrity / window-station permission audit

Date: 2026-11-28
Branch: `feature/c16-g23-4c-final-integrity-winsta-audit`
Base: `feature/c16-g23-4b-final-foreground-desktop-audit`
Status: committed, **Windows native user acceptance pending**.
This is the *last* compatibility-investigation task in the agreed C16 scope.
Do not merge it as a Discord/Steam mouse fix; it emits diagnostic categories
only and changes NO live gesture or Windows input backend.

## Why exactly one more attempt?

Owner's G23.4b Windows experiments had 3 repeated runs with:
- `focus=stable input_desktop=same window_station=present`
- `SetCursorPos result=send_failed error=no_extended_error clip=full/full point=origin/origin`
- `SendInput result=readback_mismatch error=none clip=full/full point=origin/origin`
- Offline QA: new G23.4b 26/26, prior G23.4a 21/21, G9 1286/1286,
  .NET build passed (preexisting CS0649), avatar smoke 908/908.

Previously (G23.4 and G23.4a) PowerShell-controlled windows accepted
pointer moves, while owner-confirmed Discord-stable trials did not.
Firefox/Chrome/Edge/WhatsApp/LINE gesture cursor works; Discord,
Steam and Ollama GUI are unverified/nonfunctional under this setup.
Thus neither fullscreen, camera, hand mapping, nor substituting
SendInput absolute alone explains the findings.

An external Google AI suggestion raised elevated integrity/UIPI as
another hypothesis. Microsoft states SendInput is subject to UIPI and
SetCursorPos requires WINSTA_WRITEATTRIBUTES on the window station.
**We had not yet measured the integrity levels of the Python process
and the actual foreground window owner, or tested whether a new
WINSTA_WRITEATTRIBUTES handle could be opened.**
Microsoft documents WINSTA_WRITEATTRIBUTES as **0x0010**, not 0x0020.

## What G23.4c actually checks (read-only only)

New script:
`satou/control/gesture_win32_integrity_audit_g234c.py`

- After exact typed consent in an interactive, **non-administrator**
  Windows terminal, 6s Alt+Tab and three foreground stability samples,
  obtains the currently foreground window's process ID only internally
  (GetWindowThreadProcessId).
- Reads this process's security token using the minimum
  `PROCESS_QUERY_LIMITED_INFORMATION` and `TOKEN_QUERY` rights.
  Reads current Python process token separately. The only exported
  values are coarse integrity labels (`untrusted/low/medium/medium_plus/
  high/system/protected/unknown`), token elevation (`yes/no/unknown`),
  and a relative comparison (`higher/same/lower/unknown`).
  No PIDs, HWND, app names, SIDs, raw token data, or file paths
  are printed or persisted. Opened process/token handles are closed.
- Reuses G23.4b's read-only input desktop comparison. Both desktop
  and foreground must be stable for an interpretable verdict.
- Reads the current process window station's name *internally*, then
  attempts to **open another handle** with **only**
  `WINSTA_WRITEATTRIBUTES = 0x0010`. This is a read-only permission
  probe: it DOES NOT modify attributes or permissions, set the window
  station, elevate the process, or call SetCursorPos/SendInput.
  New handles are closed. It outputs `station_write=available/denied/
  unknown`. A positive new-handle probe is NOT a proof of the exact
  rights on the original process's pre-existing handle.
- The audit never moves the cursor, clicks, opens the camera, controls
  apps, calls cloud services, changes permission settings or launches
  any input automation. F12 abort remains supported.
- It does not test actual app mouse-event acceptance, and it cannot
  identify UIPI as the cause from integrity labels alone.
- Process query failures return `unknown`, **not** a guessed high
  integrity or access denial.

## User-run Windows offline QA

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-4c-final-integrity-winsta-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_4c_windows_acceptance.ps1
```

Expected (NOT yet owner tested):
- G23.4c synthetic security regression **27/27** (no native access).
- G23.4b 26/26; G23.4a 21/21; G23.4 12/12.
- G9 1286/1286; camera OFF, cursor OFF, cloud OFF.
- .NET desktop build PASS with old warning CS0649 permitted.
- Avatar smoke 908/908.
- Acceptance script does not automatically run the read-only
  security probe.

## LAST owner physical condition comparison — no admin

Stop Capri Gesture first. From a **normal**, non-elevated PowerShell
in repository root:

```powershell
python -m satou.control.gesture_win32_integrity_audit_g234c --audit
```

1. Read the prompt and type exact `UJI HAK AKSES G23.4C`.
2. Alt+Tab within six seconds to a **known-working** window
   (Firefox or Notepad). Keep it foreground through completion;
   check output when finished.
3. Repeat from the normal PowerShell and Alt+Tab to **Discord windowed**.
   Keep Discord foreground until the probe completes.
4. Send **only** the two fixed lines that begin `[G23.4c]`,
   labeling which window each was tested against. Do not share process
   listings, private window text, user tokens or screenshots.
5. F12 can abort; unknown/unstable focus invalidates the comparison.

Example only — NOT actual measured result:

```text
[G23.4c] self_il=medium target_il=medium relation=same self_elevated=no target_elevated=no station_write=available desktop=same focus=stable verdict=no_privilege_signal
```

## Explicit go/no-go criteria, based on observed results

`potential_integrity_gap`:
- The foreground process really has a higher integrity RID than Python
  and both input desktop and focus are stable. This is a **credible
  avenue for a targeted, safe fix**, NOT proof UIPI caused the failure.
- Next task is to inspect and correct any **unnecessary elevation of
  the target application** using the owner's normal OS settings.
  Do not elevate all of Capri/Satou or change Windows security defaults.
  Only consider a separate consented, bounded rerun after a concrete,
  reversible, authorized configuration correction.

`potential_station_access`:
- Opening a *new* WINSTA_WRITEATTRIBUTES station handle was denied.
  This is a **credible Win32 access investigation** to pursue, but it
  is not proof the original process handle lacks this right.
- Do not bypass permissions or automatically request elevation.
  Only continue if a documented, reversible least-privilege fix is
  identified and explicitly approved.

`no_privilege_signal` on BOTH a working application and Discord:
- This final test found no higher target integrity or observable
  station-access mismatch. It **does not prove** all permission issues
  impossible, but offers no actionable evidence for additional work.
- **Stop pursuing generic mouse compatibility now**. Mark
  Discord/Steam/Ollama as unsupported on this current configuration,
  retain gesture mouse in working applications, preserve all QA/docs.

`inconclusive`, unstable foreground, or `unknown`:
- Do NOT label the application as high integrity by guessing.
  A single benign repeat on the same stable window may clarify
  a focus transition. If access remains unavailable, close the
  investigation as not verifiable safely rather than starting new
  injection, privilege or anti-cheat work.

## Product roadmap after a no-go

- Save G23.4b and G23.4c as native evidence and mark universal pointer
  acceptance **NOT MET**, not a test regression.
- Continue Capri/Satou gesture-to-authorized-actions roadmap:
  F12/STOP, microphone permissions, avatar controls, user-approved
  application commands, keyboard shortcut/UIA where supported.
- Keep supported-app gesture cursor optional and opt-in.
- Avoid low-level driver spoofing, DLL injection, UIPI bypass,
  broad Administrator mode, persistent privileged services, ClipCursor
  modification, and repeated workarounds without proof.

## Primary Microsoft references

- SetCursorPos WINSTA_WRITEATTRIBUTES/input desktop:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- Window Station access flags:
  https://learn.microsoft.com/en-us/windows/win32/winstation/window-station-security-and-access-rights
- OpenWindowStationW / CloseWindowStation:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-openwindowstationw
- TokenIntegrityLevel and integrity labels:
  https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_mandatory_label
  https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control
- OpenProcessToken and minimum access:
  https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-openprocesstoken
- SendInput UIPI:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
