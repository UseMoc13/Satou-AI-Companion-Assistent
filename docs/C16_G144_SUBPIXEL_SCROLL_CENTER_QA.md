# C16 G14.4 — Slow Cursor, Accessible Scrolling, 150ms Gestures, Centered Startup

**Date:** 2026-11-26 (Asia/Jakarta)  
**Branch:** `feature/c16-g14-4-subpixel-pointer-easy-scroll`  
**Parent:** `feature/c16-g14-3-four-way-scroll-low-latency`  
**State:** Implementation and QA documentation committed. **593/593 offline and real Windows acceptance are PENDING**; these are targets, not observed PASS.

## Project progress and user feedback

User accepted the G14.3 gesture mapping. New feedback: slow cursor movement remains jerky, four-way fist scroll is hard to trigger and moves content only a little, neutral readiness should be **150ms** instead of **170ms**, and user wants the project progress documented. Follow-up user request: **when the approved gesture session first starts, center the Windows cursor; fist scrolling must never move the cursor, only scroll content**.

Earlier verified owner evidence: G14.2 specialized fake tests 28/28 passed, but bundled offline regression failed one legacy fist-drag test; G14.3 converted fist drag into scroll and updated the legacy suite. No G14.3 aggregate PASS was supplied in this turn. Do not invent a successful 575/575. Several G14.2 sessions stopped with `manual_pointer_takeover`; that fail-closed guard remains active and should be investigated separately if unexpected stops recur.

## Preserved gesture map

| Hand pattern | Cursor | Desktop interaction |
| --- | --- | --- |
| ✊ Fist | **Fixed** | Four-way `WHEEL` (up/down) or `HWHEEL` (left/right), no click or drag |
| Thumb + index only | Can move | Sustained LEFTDOWN after deliberate dwell, LEFTUP on exit |
| ✌️ Index + middle | Can move | Sustained RIGHTDOWN after deliberate dwell, RIGHTUP on exit |
| 🖐️ Fully open palm | **Fixed** | Release held mouse buttons; safe neutral rearm |
| 👆 Index only and other valid single-hand poses | Move only | No click, hold, or scroll |
| No hand / multiple hands / invalid landmarks | **Fixed** | No action; release any held button |

G14.4 retains mandatory exact typed session approval, process GESTURE lease and cooperative G7 desktop input lock, F12/ESC/Q/window-close stops, physical mouse-button and pointer-takeover stops, max 10min session, no unbounded background automation, 15s sustained-button hold cap, 100 scroll-command cap, and local-only camera+landmark processing. No cloud, screen reading, frame saving, raw point logging, file operations, or keyboard injection.

## Implemented improvements

### 1. Smooth low-speed cursor

`satou/control/gesture_three_modes_g14.py`:
- Palm-motion normalized deadzone **0.0045 → 0.0012**, increasing sensitivity to small deliberate movements. Tiny jitter remains filtered by the EMA.
- Adaptive landmark EMA changes **0.39–0.87 → 0.30–0.82** with gain term `speed * 6`. Slow movements are stabilized without excessively delaying large hand movement.
- **Fractional target accumulator** `pointer_fractional` preserves fractions of a screen pixel between camera frames rather than rounding them away on each update. Values reset to current expected cursor position at gesture changes, hand loss, or session stop.
- Re-clamp the floating target relative to last expected Windows cursor position, preserving original Balanced **54 px/axis/frame** or Fast **96 px/axis/frame** caps. The entire Windows virtual desktop remains accessible.
- This is not frame interpolation between webcam frames; native acceptance must verify smoothness under actual camera FPS.

### 2. Easier and stronger scrolling

- Fist relative displacement threshold **0.032 → 0.018**; quiet return zone **0.015 → 0.008**. Thresholds are normalized MediaPipe camera coordinates.
- Minimum interval between accepted scroll commands **105 → 85 ms**.
- Each Windows wheel command changes `mouseData` from ±120 to **±240**, corresponding to **two standard Windows wheel notches** (the actual movement in an app depends on its own scrolling behavior and OS settings).
- Fist scroll still uses dominant-axis selection (1.2:1 separation), resets scroll anchor on exit, never moves pointer, never presses mouse, retains 100-command/session and 15s continuous fist backstops.
- Horizontal native wheel relies on target app support; not a promise that every app scrolls horizontally.

### 3. Gesture responsiveness

- Neutral `NEUTRAL_DWELL_MS`: **170 → 150ms exactly**. This is neutral rearming only; click-hold 490ms, fist 160ms, other safety checks remain.

### 4. One-time cursor centering on session startup

`satou/control/gesture_runtime_g14.py` and `satou/control/gesture_windows_input_g14.py`:
- The runtime must receive the NEW G14.4 exact consent and open the webcam successfully.
- It first waits for existing `CursorPrearmStability` to report a stable, unattended pointer; it checks the same GESTURE lease, F12, physical mouse buttons and unchanged expected prearm coordinates before any pointer movement.
- It reads **primary monitor dimensions** from Win32 `GetSystemMetrics(0/1)`, computes `(width//2, height//2)`, and sends one `SetCursorPos`. A fake cursor without native `primary_screen_center()` can fall back to the virtual-desktop rectangle center in synthetic tests only.
- **The cursor is centered once per approved session**, never on every tracking frame, during fist scroll, after losing the hand, or during pointer takeover. The returned physical position must match the center before creating `ThreeGestureGate`, so expected mouse position is consistent with the intentional recenter and doesn't incorrectly trigger takeover.
- Failures to center, invalid screen coordinates, F12/physical mouse movement or missing permission fail closed before gesture actions; no retries/forced recenter after user movement. Startup positioning counts as one native move but is outside the gesture-gate `moves` counter.

### 5. Confirmation: scroll means only document movement

The fist scroll path calls **only** `scroll_wheel(direction)`; it does not call `cursor.move()` or any button DOWN. Four-way wheel direction is determined by fist displacement from its local pose entry anchor while the Windows pointer stays wherever it last was (now centered at startup unless moved later by a cursor-only gesture).

A document/app under that pointer can receive vertical/horizontal wheel events; scrolling the document is not equivalent to moving the cursor. New fake-device tests assert zero additional `cursor.move` calls during all four directions and open-palm release after scrolling.

## Windows QA — run before actual input

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-4-subpixel-pointer-easy-scroll

# OFFLINE. No real webcam, cursor or cloud.
python -m unittest discover -s tests -p "test_c16_g144_slow_cursor_easy_scroll.py" -v
python -m unittest discover -s tests -p "test_c16_g144_startup_center_scroll_stationary.py" -v
python -m unittest discover -s tests -p "test_c16_g143_four_way_scroll.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Expected targets:** 13/13 slow-pointer/easy-scroll tests, 5/5 center+stationary-scroll tests, 36/36 revised G14.3 suite, and **593/593** curated offline cases across 33 suites. These counts have not been observed on the user's local Windows machine. Do not use real gesture input if any offline test fails.

## Native acceptance (only after offline QA passes)

Use a disposable document or browser page with safe vertical/horizontal scroll content (horizontal scroll support must be present to validate LEFT/RIGHT). Stop other mouse control software. **The cursor will automatically jump ONCE to the primary screen center** when the manually approved camera session passes initial stability checks. Keep physical mouse and F12 available.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"

# Try Balanced first
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced
```

Exact new one-session approval:

```text
IZINKAN KONTROL GESTUR DESKTOP G14.4
```

Test sequence:
1. Wait until camera is active and stable, then confirm cursor moves **once** to primary screen center. It must not keep snapping back; any human movement during prearm prevents the center action rather than fighting it.
2. 🖐️ Open palm: cursor is frozen, no click; neutral readiness occurs at 150ms.
3. 👆 Index-only: slow hand movement should cause small, more continuous cursor steps; compare full-desktop reach and pointer jitter on still hand.
4. Move the cursor over a harmless scrollable page, open palm, form ✊, then move fist up/down/left/right. **Cursor must not change position** at any moment in fist-scroll mode; only content beneath it should scroll. The document should scroll more visibly per motion than G14.3. If horizontal scroll does nothing, first check whether the app supports HWHEEL.
5. Thumb+index and peace holds still work and release reliably when the pose changes, hand disappears or F12 is pressed.
6. Test F12 during scroll/hold; camera closes and no synthetic held button remains. Test manual physical takeover separately.
7. If the program stops unexpectedly with `manual_pointer_takeover`, preserve the stop reason and approximate user-observed scenario; do not disable the guard or change its 6px tolerance merely to force a PASS.

## Rollback/privacy

The parent `feature/c16-g14-3-four-way-scroll-low-latency` remains unchanged. G14.4 does not touch Capri settings, voice, Groq, local Ollama, user files or private memory. Preserve all untracked files (`.env.backup`, model assets, venv, manifests). Never use `git clean`, `git reset --hard`, force push or `git add -A`.

The next work after native G14.4 acceptance should be a focused cursor-timing/physical-takeover audit and then local Capri gesture settings for speed, smoothing, scroll sensitivity and deadzone. 
