# C16 G23.3o — Cross-Application Gesture Handoff + Shaka Recognition

Date: 2026-11-27
Base: feature/c16-g23-3n-unified-start-pose-bubble
Branch: feature/c16-g23-3o-cross-app-session-shaka
Status: code committed; Windows offline and physical fullscreen acceptance pending

## Owner feedback

- The owner tested the physical Capri session and reports other finger
  Push-to-Talk poses working, while Shaka still does not trigger.
- Gesture camera control stops when switching into another application;
  the owner wants gesture to continue in ordinary windows and fullscreen.
- Previous G23.3n owner log showed 1196/1196 Python offline PASS and
  .NET desktop build PASS. Its avatar smoke initially failed on
  unrelated CS0246; hotfix dd391c64 replaced the test-only unlinked
  class reference. Do NOT claim 902/902 was owner-verified yet.

## Root causes found during code audit

1. G14's camera loop treated physical mouse button down as an immediate
   terminal `mouse_button_held`, even if the owner was merely clicking
   into another window. Gate-level manual cursor position protection
   could also detect a focus handoff as `manual_pointer_takeover`.
2. OpenCV's window visibility probe treated a lost or hidden preview
   as `window_closed`. A fullscreen/borderless foreground app can
   hide the camera preview without revoking camera permission.
3. Shaka is thumb + pinky. G12's thumb heuristic can classify an
   extended thumb as bent or unknown when the hand is angled.
   G23.3n already compared pre/post-deadzone states; however both
   can still report pinky-only/uncertain on some real hands.

## G23.3o changes

### Cross-app continuation — native consented Capri Windows ONLY

- Read-only Windows GetForegroundWindow identity detects a foreground
  change. The handle value is NEVER logged or exposed to the UI.
- Physical mouse button down or app focus changes pause gesture
  movement, click, drag, scroll and ongoing mic hold; they do not
  terminate the camera session in the native, explicitly consented
  Capri runtime. Any synthetic mouse hold gets UP-only cleanup.
- Once external physical buttons are released, or a foreground app
  changes and/or warps the cursor, the existing cursor gate acquires the
  current desktop position as a new baseline
  without clearing session quotas or authorizing new actions.
- A visible **Open Palm** for at least 150ms is required to re-arm
  desktop gesture input and microphone after a handoff. Until then
  all hand input is passed to the action gate as no hand.
- A fullscreen foreground can make the OpenCV preview HWND
  invisible. On native Capri sessions the preview is suspended, and
  the camera/mouse session remains authorized. It does NOT recreate
  that preview window; F12 and the desktop STOP/RELEASE are still
  the explicit ways to terminate it.
- The original older G14 mode and injected mock sessions retain their
  physical-button stop and closed-preview semantics. Existing camera
  error, failed output release, invalid cursor position, lease
  revocation and session duration continue to fail closed.
- No keyboard injection, window-title inspection, process allowlist
  bypass, window activation or extra microphone instances were added.

### Shaka — bounded thumb geometry fallback

Only when the owner selected **Shaka** in Gesture Control and its
usual five-finger classifiers fail to detect Shaka, compare thumb
landmark geometry. Allow Shaka only if index, middle and ring are
all definitely folded; pinky is definitely extended; and thumb
distal direction, base-to-tip reach, and distance from index MCP
all independently show a clearly spread thumb. Unreliable or
unrelated poses never promote to a mic action. Normal mic session
consent, 300ms dwell and VoiceEngine recorder ownership stay unchanged.

### Diagnostics & QA

- Status line displays allowlisted selected/observed mic pose names
  and app handoff state only; never raw child stdout or camera frames.
- New fixed diagnostic messages are `app_focus_changed`,
  `external_mouse_pause`, `external_mouse_rearmed`,
  `pointer_takeover_pause`, `neutral_rearmed` and `preview_hidden`.
  Native camera input does not auto-resume until the user deliberately
  holds Open Palm for 150 ms. During this pause, voice holds cancel and
  mouse/scroll/keyboard injections do not run.
- `tests/test_c16_g233o_cross_app_shaka.py` has 12 synthetic
  cases covering cursor rebase, physical mouse/F12 gates, synthetic
  held button release, mapped rule neutral rearm, and strong/bent
  Shaka geometry. G9 offline expected count: **1208**.
- Desktop smoke is not changed: expected 902/902.

## Windows owner regression

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3o-cross-app-session-shaka
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3o_windows_acceptance.ps1
git status --short --branch
```

Expected, not yet verified on Windows:
- New G23.3o 12/12
- G9 fixed bundle 1208/1208, camera OFF, cursor moves 0, cloud OFF
- S15 legacy mic 9/9
- .NET desktop build success (historic CS0649 warning may remain)
- Avatar smoke 902/902

## Physical Windows acceptance

```powershell
.\Start-Capri-Full.cmd
```

1. Start Capri, Gesture Control > Hold-to-Talk ON > Shaka, save.
2. Start Gesture and approve the unified popup with "MULAI + MIC".
   Confirm camera ACTIVE, the preview/status is visible.
3. Hold Shaka >=300ms: check selected/observed status, bubble says
   "Sedang Mendengar..." and existing three-button timer runs.
   Speak, release, confirm Capri answer bubble and TTS.
4. Gesture cursor (e.g. index pose) should move normally in a
   non-fullscreen application such as Notepad or File Explorer.
5. Change foreground using the physical mouse or Alt+Tab:
   session must remain active; physically held mouse pauses gesture;
   release mouse, hold Open Palm 150ms, then gesture resumes.
   Confirm no phantom click/drag/scroll and F12 still stops.
6. Try a borderless fullscreen application, then an exclusive
   fullscreen application (if applicable). F12 and STOP must
   remain available. If an app ignores Windows SendInput or locks
   cursor via raw input, the camera may remain active while OS
   pointer/control does NOT work; do NOT bypass app integrity,
   anti-cheat, UIPI, secure desktop or elevation boundaries.
   Record its status/failure rather than treating it as validated.
7. Minimize/hide the camera preview; camera and gesture are
   independent. Preview is not forcibly reopened over a fullscreen
   app; STOP / F12 exits the session.
8. Confirm manual F9, mic toolbar, Shaka reply, non-Shaka mic poses,
   no double microphone, time cap, and no memory/screen/audio data
   in the gesture status packets.

The code is a best-effort cross-app compatibility increment, NOT a
promise that exclusive fullscreen games accept synthetic Windows input.
Physical hardware and focus-switch acceptance remain mandatory.


## Fullscreen preview hardening (final checkpoint)

Native OpenCV `getWindowProperty`, `imshow`, or `waitKey` may
raise when another application takes fullscreen ownership and hides
or destroys HighGUI windows. On the approved native Capri Windows
session only, these *preview UI* exceptions suspend future HighGUI
drawing/pumping without killing the webcam frame/inference and
gesture-input worker. On synthetic/legacy sessions, the earlier
preview-close/exception behavior remains unchanged.

The native foreground HWND is used as an opaque read-only change
signal only; no HWND IDs, titles, application names or coordinates
leave the local process. Unexpected cursor displacements in fullscreen
also enter an explicit no-input pause followed by Open Palm rearm,
rather than blindly injecting actions into a recentered window.
This is NOT a bypass for apps that reject SendInput / raw-input
mouse or Windows secure/elevated/anti-cheat surfaces.

Owner has not yet performed the latest Windows test. Target:
12/12 new synthetic tests, 1208/1208 offline bundle, 9/9
legacy mic, .NET build successful, desktop smoke 902/902.
