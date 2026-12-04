# C16 G23.3w — Live input decision audit & external project research

Date: 2026-11-28
Base: feature/c16-g23-3v-cross-app-lifecycle-audit
Branch: feature/c16-g23-3w-live-input-decision-audit
Status: committed diagnostic increment; native Windows QA and hardware acceptance pending.
Shaka PTT: owner-confirmed not working, deferred; no changes or retests.

## Owner evidence

Owner screenshot (20261127-171215) shows Capri Gesture Control
`ACTIVE · MAPPING G19.3`, camera still supplying frames, about
16 FPS, 46 ms inference, 68 ms capture, 265 frame drops;
owner observes cursor/input not responding in Discord and other apps.
These performance counters show a live process, NOT proof that
Windows input was requested or accepted. The attached owner log
Pasted text(20261127-171224).txt verified:
- G23.3v new tests 10/10 PASS
- G9 offline **1262/1262 PASS**, camera OFF, cursor_moves=0, cloud OFF
- .NET production build PASS (pre-existing CS0649 warning only)
- Avatar smoke **902/902 PASS**
- Actual cross-app pointer interaction remains UNVERIFIED/FAILING.

## Relevant external evidence (original URLs)

A. Microsoft SetCursorPos / ClipCursor:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getclipcursor

SetCursorPos can be clamped to the current cursor clip rectangle,
and works only on the calling thread's input desktop. A read-only
GetClipCursor inspection can distinguish cursor confinement.
DO NOT call ClipCursor(NULL) to override another app's capture.

B. Microsoft SendInput / mouse input:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
https://learn.microsoft.com/en-us/windows/win32/inputdev/about-mouse-input

SendInput is restricted by UIPI and target integrity. Neither
return value nor GetLastError conclusively identifies UIPI failures.
Mouse capture/focus can affect routing of pointer versus click/wheel
input. Do NOT elevate Capri or inject fake window messages as a
workaround.

C. Similar user report: PyAutoGUI can move mouse in Notepad but not
some other programs:
https://stackoverflow.com/questions/61211006/pyautogui-mouse-click-not-working-in-certain-programs/65296313

This is ANECDOTAL matching symptom, not proof the same Windows
mechanism causes the owner's Discord failure.

D. Reference open-source designs:

- https://github.com/Agni-glitch/HandGestureSoftware
  Gesture UI shows detected pose, intended action and cursor marker
  versus actual pointer. Its pinned camera preview is click-through
  and does not steal target input. This suggests comparing separate
  stages: hand/pose → mapping/gate → Windows cursor outcome.
  It also has per-app gesture policy, but do NOT silently introduce
  process/window allowlisting into Capri.

- https://github.com/Rcidshacker/airmouse
  Windows MediaPipe virtual mouse using SendInput, including
  MOUSEEVENTF_VIRTUALDESK for multi-monitor absolute movement. This
  is a reference to compare backend design, not guaranteed compatible
  with Discord/fullscreen or Satou's existing permissions.

- https://github.com/Fluffer/AutoClicker
  Documents that Win32 background PostMessage-style clicks are often
  ignored by modern Chrome/Electron interfaces, while UI Automation
  can invoke accessible controls. UIA is a fundamentally different
  permissioned, target-specific interaction, not a generic replacement
  for OS pointer injection or game fullscreen input.

- https://github.com/microsoft/terminal/issues/16268
  A real UI app issue about PyAutoGUI mouse click/drag selection
  failure: another example of cross-application injection differences,
  not direct evidence that Discord itself blocks mouse gestures.

- https://github.com/microsoft/PowerToys/issues/51077
  Mouse Without Borders issue triage documents cursor movement and
  button injection taking separate Windows code paths, including
  "moves but cannot click", fullscreen/focus-specific blocks, and
  foreground-app input acceptance differences. It is an analogous
  input stack, NOT proof that this is Satou's failure mechanism.

- https://github.com/electron/electron/issues/33281
  Electron Windows 10/11 issue reports mousemove forwarding missing
  when some non-Electron windows are focused while click-through
  works; specifically involves setIgnoreMouseEvents forwarding,
  NOT Satou's Win32 SendInput. Use only as evidence that
  Electron/focus-specific event behavior can differ by app.


## Diagnostic change: do not mistake ACTIVE for input success

A new fixed, local-only line, sampled max once per 1.5 seconds:
`[C16-G23W] pose=index_only mode=move gate=moving ready=1 rearm=0 moves=123`

Fields are fixed / allowlisted:
- `pose`: recognized five-finger label (no landmark/coordinates)
- `mode`: actual session-frozen mapping action class (not UI draft)
- `gate`: mapped decision outcome: `no_hand`, `neutral`,
  `disabled`, `tracking`, `rearm`, `blocked`, `moving`,
  `rate`, `dwell`, `action`, `other`
- `ready`: whether legacy mapping gate is armed
- `rearm`: whether external-pointer neutral is pending
- `moves`: bounded count of accepted gesture cursor moves

CapriGestureProcess displays a compact bounded
`Pose=... Map=... Gate=... R=x/y Moves=n`
suffix next to its existing ACTIVE status. C# checks strict grammar
before display. No UI control changes authority, consent or data.
No raw child stdout, screen content, window names, process IDs,
coordinates, camera images, text, mic audio, network or cloud.

### Interpret a failed real-world session

- `Pose=neutral_none` / `Gate=no_hand`: input problem is before
  mapping; inspect camera hand detection and dropped-frame counts.
- `Pose=index_only Map=off` / `Gate=disabled`: saved mapping
  intentionally disables that pose. Fix using Gesture Mapping UI
  under explicit owner choice, not automatic permissions.
- `Gate=rearm R=0/1`: handoff neutral requirement still pending;
  inspect whether Open Palm actually arrives and why it resets.
- `Gate=tracking`: frame interval / tracking gap resets the gate;
  owner screenshot shows meaningful frame drops. Needs performance
  evidence before adjusting thresholds.
- `Gate=moving` and `Moves` increases while pointer stays frozen:
  Windows has refused/clipped/repositioned input, or another owner
  counter isn't observing rejection; a read-only cursor readback /
  GetClipCursor comparison is next, not another heuristic.
- `Gate=blocked`: OS refusal or pointer handoff already detected;
  existing G23.3v safe pause applies.
- `Gate=other`: capture fixed existing decision reason locally in
  a future controlled diagnostic, not arbitrary stdout.

## Windows QA / physical comparison

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3w-live-input-decision-audit
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3w_windows_acceptance.ps1
```

Expected, NOT YET owner verified: G23.3w 10/10,
offline QA 1272/1272, legacy mic 9/9, production build PASS,
avatar smoke 902/902.

After QA, start `.\Start-Capri-Full.cmd` and explicitly approve
Gesture session. With Settings visible, hold a known working
cursor-moving pose in Notepad, then Discord. Record:
`Pose, Map, Gate, R, Moves` and ACTIVE/OFF state at each point.
Keep Discord fullscreen and screen-sharing tests separate from
ordinary windows. Also check whether physical mouse works in the
same app state. Do NOT send Discord private content, camera frames,
window titles, screenshots of private chats or raw microphone data.

This milestone provides empirical INPUT DIAGNOSIS, not a claim
that Discord accepts gesture mouse movement or click.
Do not merge as stable until owner verifies native input behavior.
