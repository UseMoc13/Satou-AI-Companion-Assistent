# C16 G23.3s — Discord-specific gesture stop audit

Date: 2026-11-27
Branch: feature/c16-g23-3s-discord-stop-audit
Base: feature/c16-g23-3r-focus-continuity-stop-diagnostics
Status: code committed; Windows QA + Discord hardware investigation pending.

## Confirmed owner observations

- Owner reports switching among ordinary applications/windows and
  Capri Settings is NOW SAFE as of G23.3r. Preserve this behavior.
- Opening Discord still shuts down the gesture session.
- G23.3r Windows log Pasted text(20261127-162957).txt verifies:
  6/6 focus tests, full G9 offline **1228/1228 PASS**, native desktop
  build PASS (historical CS0649 only), avatar smoke **902/902 PASS**.
- The owner's main Voice+Capri console log does not show gesture
  subprocess stop reason because the WinForms managed gesture watcher
  owns that child process and only publishes bounded status text.
- Shaka PTT is NOT WORKING on this camera and is formally DEFERRED;
  do not try more classifier thresholds or ask the owner to retest.

## Why this increment is targeted DIAGNOSTICS, not a generic bypass

An immediate exit upon opening Discord can originate from one of
several different boundaries: lost camera frames, failed OS input,
gesture input gate, native inference, fullscreen preview, explicitly
requested stop, or an external process crash. The owner log does not
contain a trustworthy stop reason for this specific scenario. It
would be unsafe to disable camera stall, lease, F12, pointer readback,
or actual input failures merely because Discord was foreground.

G23.3s adds fixed, privacy-safe breadcrumbs to locate the problem:
- Native camera runtime tracks the current high-level phase only:
  `preparing`, `landmarker`, `camera_open`, `owner_loop`,
  `prearm`, `inference`, `input_gate`, `preview`.
- On previously swallowed generic errors, child stdout sends a
  bounded marker:
  `[C16-G23S] failure phase=<fixed> kind=<fixed>`
  where kind is `permission`, `io`, `value`, `runtime`,
  or `other`. No exception message, window title, process name,
  raw path, cursor coordinate, frame/landmark, recording, or
  conversation is printed.
- C# CapriGestureProcess validates both values via exact allowlists.
  The normal OFF status includes `stage=...` and `kind=...`
  if available; existing `OFF · reason` remains authoritative.
- Normal camera/session flow, window focus handling and synthetic
  input are unchanged. F12/STOP, explicit consent, voice owner,
  session caps and existing fail-closed guards remain unchanged.
- Six new synthetic tests enforce fixed diagnostics and no disclosure.

## Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3s-discord-stop-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3s_windows_acceptance.ps1
```

Targets NOT YET owner-confirmed:
- G23.3s new tests: 6/6
- Offline QA **1234/1234**, camera OFF, cursor_moves=0, cloud OFF
- Legacy Mic 9/9
- .NET build PASS; existing CS0649 may remain
- Avatar smoke 902/902

After automated checks, `.\Start-Capri-Full.cmd` and Start Gesture
with explicit consent. Validate Settings and Notepad still work, then
open Discord once. If gesture ends, read the **Gesture Control status**
`OFF · <reason> [· stage=... · kind=...]`.
Send ONLY the fixed OFF status / label (and whether camera preview
closed, stopped updating or remained visible), not the whole personal
chat. This is the minimal evidence for deciding whether the next
change should target camera capture, preview, input gate or managed
session teardown.

If the child process terminates without a stop reason and status says
`OFF · proses selesai`, that suggests an external/native-process exit
that does not execute the usual Python cleanup. Further lifecycle/
exit-code diagnostics, rather than weakening safety checks, are
needed.

Shaka remains intentionally out of scope.
