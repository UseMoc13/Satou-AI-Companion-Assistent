# C16 G14.5 — Center Cursor Once on Start; Fist Scroll Must Never Move Cursor

**Date:** 2026-11-26  
**Branch:** `feature/c16-g14-5-start-centered-wheel-only`  
**Parent/rollback:** `feature/c16-g14-4-subpixel-smooth-easier-scroll`  
**Current status:** Code and synthetic regression tests committed. **615/615 offline QA and physical Windows acceptance PENDING**, not yet verified on the owner's PC.

## User-approved behavior and interpretation

The owner added two precise requirements while G14.4 work was being finalized:

1. At the **start of a new manually approved local G14.5 webcam gesture-control session**, put the Windows cursor in the **middle of the primary display**. For multi-monitor systems this means the center of the primary screen, **not** the geometric center of all monitors (which might be a seam between displays). No cursor repositioning occurs merely when importing modules or launching Capri normally: G14 is still an experimental explicit CLI, not an always-on Capri feature.
2. When ✊ fist scroll is active, **do not move the cursor**. Scroll the application content only, using native vertical WHEEL and horizontal HWHEEL events. The application under the stationary pointer receives those scroll events; horizontal movement works only in apps that support HWHEEL.

The existing G14.4 gesture map, held-left/held-right semantics, subpixel smoothing, stronger 240-unit scroll, 150ms neutral arming, F12 emergency stop, physical mouse takeover, G7 cooperative input lock, and local-only privacy boundaries are preserved.

### Native startup positioning contract

- Only **AFTER** exact one-session typed consent, the local G7 input lock and GESTURE lease, successful model/dependency checks and successfully opened camera, instantiate the local Windows cursor backend and perform the one startup positioning attempt.
- `GestureWindowsCursor.primary_screen_center(bounds)` uses Windows `GetSystemMetrics(SM_CXSCREEN=0, SM_CYSCREEN=1)` and validates that the resulting point is inside the already validated virtual desktop. On the primary monitor, the origin is (0,0), including when secondary monitors use negative X coordinates. Pure synthetic cursors without this method use their supplied mock ScreenRect center.
- `approved_session_center` rechecks lease, F12, physical held mouse buttons, original cursor position and cursor bounds immediately before moving. If the user/another controller has moved the cursor in the meantime, it returns `manual_pointer_takeover`, does **not** overwrite that position and stops the session.
- If the target equals the current cursor position, there is **no movement call**. Otherwise issue exactly **one** bounded `SetCursorPos` call (through the previously approved `cursor.move` method), then verify the actual cursor is within 6 pixels of its requested center. On failed move or failed postcheck, stop and do **not** retry or restore.
- Construct `CursorPrearmStability` **AFTER** the startup move so it observes the new centered position as its baseline. After prearm, `ThreeGestureGate` also initializes `expected` from the centered cursor position. The center move is intentionally not counted as a gesture move (`G14Result.moves`).
- There are **no further automatic centering calls** while the session is active, during scroll, on F12, on manual mouse takeover or at shutdown. Do not forcibly recenter to conceal real pointer takeover. The full virtual desktop remains reachable afterwards with move-only gestures.

### Stationary-cursor scroll contract

- In `ThreeGestureGate`, the ✊ state invokes `_scroll` only. It does **not** call the cursor's `move` / Win32 `SetCursorPos`, nor LEFTDOWN, RIGHTDOWN or drag operations.
- The `scroll_wheel(direction)` backend emits **one** native `SendInput` wheel packet with mouse `dx=0`, `dy=0`, and `dwFlags=0x0800` (vertical) or `0x1000` (horizontal), with fixed signed delta of **±240 wheel units**. No synthesized keyboard shortcuts and no `SetCursorPos` in scroll path.
- After each wheel packet, verify physical-button/F12/last-expected-pointer safety again; stop on unexpected positional takeover instead of silently repositioning the pointer.
- A **140ms exit grace** suppresses cursor movement from transient fist-to-other-pose misclassification. Brief accidental one-frame `MOVE` states during fist scrolling keep the pointer frozen. A genuinely sustained move-only pose can regain cursor movement after that grace, with a **fresh movement anchor** to prevent a sudden jump. Open palm and hand loss freeze immediately without waiting.
- Existing limits remain: wheel threshold **0.017 normalized**, return quiet zone **0.006**, at most one scroll every **100ms**, **100 scroll events per session**, and **15 seconds maximum continuous fist pose**. The user can stop scrolling by returning the fist to its start position or opening the palm.
- The physical pointer itself is not permanently locked: moving the real mouse remains a manual takeover signal. We do not inject suppressive pointer movements or OS hooks.

### G14.5 permissions and privacy

The startup cursor move is a real Windows action, so this version **requires a new, exact typed approval**. Previous G14.4 approval does not activate the recenter feature:

```text
IZINKAN KONTROL GESTUR DESKTOP G14.5
```

No webcam frames, landmark arrays, screen text, personal files, window titles, cursor coordinates or raw sensor evidence are stored, logged or sent to Groq/cloud. No image/model changes. No app startup hook or Capri settings integration. Only explicit opt-in CLI.

## Offline synthetic QA — run before hardware

From the repository's root on Windows PowerShell:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g14-5-start-centered-wheel-only

# No camera opens, no physical Win32 pointer/scroll injection.
python -m unittest discover -s tests -p "test_c16_g145_start_center_scroll_pointer_lock.py" -v
python -m unittest discover -s tests -p "test_c16_g144_subpixel_scroll.py" -v
python -m unittest discover -s tests -p "test_c16_g143_four_way_scroll.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

**Target, not measured on owner's PC:** G14.5 **23/23**, G14.4 **17/17**, G14.3 **36/36**, aggregate **615/615 across 33 suites**. Tests use fake cursor/F12/buttons, fake camera & tracker, and native packet structs with a stubbed SendInput. They verify primary-screen center even with negative-coordinate secondary monitor, no move before consent/camera, one startup move, postcheck and takeover rejection, and that scroll events don't carry pointer coordinates or increment subsequent `cursor.move` counts.

If any suite fails or source throws, **do not run live G14.5 until the regression is fixed**. A green synthetic suite is NOT proof of smooth movement or successful scroll on real apps.

## Physical Windows acceptance — only AFTER offline QA passes

Use a disposable local scrollable test document/webpage with vertical and horizontal scrollbars; avoid explorer items, important data, finance/email interfaces, installers, settings, or any app with destructive click targets. Keep physical mouse and F12 immediately reachable.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_runtime_g14 --three-gesture-balanced
```

**Warning:** This is a REAL webcam session with REAL Windows cursor repositioning, cursor movement, wheel events and held mouse button input. Type the new approval phrase above manually for the session.

1. After camera startup and approval, cursor should move **once to the middle of the primary monitor**, then remain there until the user moves the hand in an allowed cursor-moving pose. Prearm waits for stability; there should be no repeated startup centering.
2. Raise five fingers 🖐️ and move your hand: cursor must stay in place.
3. Show a move-only pose such as index-only 👆 and verify cursor can move across the full virtual desktop. Return to 🖐️ to freeze it where it is (NOT back at center).
4. Position the cursor over scrollable content with index-only. Open palm, then fist ✊. Move fist up/down/left/right: **content scrolls while cursor coordinates remain unchanged**; use the visible cursor position to judge, and don't mistake page animation for pointer movement. No drag or left-button hold from fist.
5. Briefly lose a frame of fist classification: cursor should remain frozen, not jerk across the display. Change to a sustained index-only pose if you wish to move cursor again; new movement anchor should prevent a jump.
6. Press F12 during scroll or held LEFT/RIGHT gesture and confirm all input stops and any held mouse button releases. Test mouse physical takeover in a separate session.
7. On an application with no horizontal scroll support, horizontal HWHEEL events may have no visible effect. That is app-dependent, not necessarily a failed packet.

## Regression and rollback record

G14.4 `feature/c16-g14-4-subpixel-smooth-easier-scroll` is preserved for rollback, with its earlier unverified **592-case target**. G14.3 baseline `feature/c16-g14-3-four-way-scroll-low-latency` and the user's original G14.2 logs are retained in separate docs. Historical G14.2 real sessions repeatedly ended in `manual_pointer_takeover`, which remains an intentional safety stop; this milestone does not disable or widen the guard.

**Keep all local files** including models, virtual environments and untracked backups. Never run `git clean`, `git reset --hard`, `git add -A` or force push.
