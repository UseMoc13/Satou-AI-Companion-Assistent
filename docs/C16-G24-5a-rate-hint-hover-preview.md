# C16-G24.5a — Verified rate indicator UX + borderless hover camera controls

Date: 2026-11-28 Asia/Jakarta
New branch: `feature/c16-g24-5a-rate-hint-hover-preview-controls`
Base: `feature/c16-g24-5-dock-theme-cursor-feedback`
Status: **CODE IMPLEMENTED / COMMITTED; new Windows owner QA still PENDING.**

## Verified starting point

Owner sent `Pasted text(20261128-071908).txt` after running
`scripts/g24_5_windows_acceptance.ps1` on Windows:

- **49/49** G24.5 theme synthetic tests; **43/43** preview; **36/36** keyboard.
- G9 complete **1414/1414 PASS**, camera=OFF, cursor_moves=0, cloud=OFF.
- .NET Desktop build **SUCCESS** with one pre-existing CS0649 warning.
- Desktop avatar smoke **952/952 PASS**.
- Native local camera preview shown, Night City / Dock theme rendering.
- The new cursor rate label was *not observed* during owner's manual use.

Owner screenshots of actual native Settings show `Rate C30/5s D6/30s S100/60s`
but also `Gate=rearm`, `Map=off`, `HANDOFF physical_displacement`.
**That Rate C... line represents selected LIMITS, not actual quota consumption or denial.** Thus these screenshots do NOT show the required `TRUE_RATE_DENIAL` event. Gate source is `MappedGestureGate.tick`:
`mapped_action_rate_limit`, `mapped_drag_rate_limit`,
`mapped_scroll_rate_limit` only when an authorized input attempt
actually fails its relevant budget check. Runtime emits strict fixed
`[C16-G224] TRUE_RATE_DENIAL ...` once/second, parent validates it with
`ParseRateDenialStatus`, then optional custom WinForms cursor text appears.
Ordinary `mapped_cooldown`, `rearm`, handoff, dwell and filled-but-idle
quota must NOT be called a real rate denial.

## New implementation

### 1. TEST TEXT DI KURSOR (visual-only)

Settings > Capri > Gesture Control > Cursor Feedback now has an
explicit **TEST TEXT DI KURSOR · VISUAL SAJA** button. It uses current
form values (even if not yet saved) and displays the real click-through
WinForms rate hint near the pointer for approximately 1.8 seconds. It
does not access camera, gesture gate, keyboard, mouse injection or
change rate quotas. This proves appearance/position independent from
the existence of a `TRUE_RATE_DENIAL`. The test refuses disabled
feedback and invalid text; it self-disposes. This button is NOT proof
that a native gesture was actually rate-denied.

### 2. Borderless ON camera preview with hover toolbar

- Own, explicitly consented, Windows HighGUI `shown` preview only:
  `_Win32WindowGuard.hide_native_caption` verifies HWND process ID is
  `os.getpid()` before stripping WS_CAPTION. WS_THICKFRAME remains so
  edge resizing is possible. If native style change or callback setup
  fails, ordinary Windows titlebar remains as safety fallback.
- An OpenCV mouse callback records only a bounded, in-frame button intent;
  it never injects mouse/keyboard events or mutates another HWND.
- Hover over the ON preview: three small Night City buttons appear in
  the upper-right of the **existing camera HUD**: **Minimize**,
  **Maximize/Restore**, **Close**. When pointer leaves, these are
  removed on next displayed frame. A compact F12 STOP hint remains on
  the preview when hover buttons are drawn.
- Minimize and Maximize/Restore call Win32 `ShowWindow` on **only the
  verified preview HWND**. The full camera/skeleton gesture session
  stays separately consented and continues; maximize skips ordinary
  corner-reposition guard while zoomed.
- CLOSE does not kill the process: it sets a local one-shot request
  consumed by the existing owner loop, which stops with
  `window_closed` and goes through the existing safety/finally
  gesture button release and camera cleanup.
- Since there is no native caption to grab, dragging the custom header
  moves only the owned preview using short non-blocking SetWindowPos
  calls. Resizing by window edges remains supported.
- Preview HIDE and OFF are unchanged, never install hover callbacks,
  never paint control surfaces or run Win32 chrome mutations; no new
  permission and no environment/AI tool execution.
- Only own native preview HWND may be restyled; matching-title foreign
  windows must remain inert.

## Windows QA (MUST RUN; not yet proven)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-5a-rate-hint-hover-preview-controls
powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1
```

If branch exists locally, switch to it and `git pull --ff-only`.
Do not remove untracked logs, custom assets or `.env` backup files.

**Expected, not yet actual PASS**: new hover suite **29/29**,
G24.5 themes **49/49**, G24.3 preview **43/43**,
G24.2 keyboard **36/36**, G19.3 mapped regression **27/27**,
curated G9 **1443/1443** (1414+29), native desktop build **SUCCESS**,
avatar desktop smoke **953/953** (952+1).

## Native owner acceptance

1. Open Settings > Gesture Control. Set **Teks indikator ON**, label
   `Cooldown` (or custom), font Night City, direction AUTO. Click
   **TEST TEXT DI KURSOR · VISUAL SAJA**. A small click-through label
   should appear by the cursor immediately without turning camera on.
   Move pointer toward screen edges; it must change sides and not
   intercept physical clicks. Test OFF: button refuses preview.
2. Save. Start a new explicit consented gesture session with a benign
   mapping (e.g. Left Click on an empty Notepad). Make sure the
   `Gate` first becomes READY (Open Palm 150ms). Use a supported
   smaller **Click/Nav limit 6/5s** for controlled testing and
   make more than 6 *fresh authorized* actions within that interval;
   each click needs the normal rearm. The Settings status must first
   show **BLOCKED CLICK/NAV** when a real budget denial occurs. Only
   then should the configured label appear at the pointer. If gate
   remains `rearm` or `physical_displacement`, it is not a true
   denial: inspect mapping/neutral rather than altering the limits.
3. Open Night City / Dock camera preview ON. Confirm Windows titlebar
   is absent; top-right custom minimize/maximize/close buttons appear
   while hovering over preview, otherwise hidden. F12 stop remains
   available. Test min/restore, maximize/restore, header-drag and
   border resize; preview must not cover Capri avatar.
4. Click preview CLOSE. Session must terminate cooperatively and
   release pressed mouse/keyboard, not leave zombie camera or stuck
   hold. Test F12 separately.
5. Repeat ON preview with Night City and Modern Black, Tiny and Large.
   HIDE/OFF must retain camera/gesture processing without window
   repaint or callback; Mic Hold/Release and keyboard slots stay
   unchanged. Watch FPS/preview latency and foreground focus takeover.
6. If borderless is unsupported in a particular Windows/OpenCV
   HighGUI backend, the native titlebar may remain rather than
   removing controls with no replacement. Record exact observed state
   and don't call the hover acceptance PASS in that case.

Do not merge to main or start G25 Stable Checkpoint before the owner
confirms Windows tests and actual pointer/native preview behavior.
