# C16 Gesture G6.3A — Windows cursor MOVE-ONLY smoke (bounded)

**Date:** 2026-11-26
**Feature branch:** `feature/c16-gesture-g6-3a-pointer-movement-smoke`
**Accepted parent:** `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`
**Status:** **Owner Windows QA ACCEPTED**: 26/26 G6.3A, 27/27 G6.2, 26/26 G6 = 79/79 passing tests, and one explicitly approved real Win32 move-only smoke completed `moves=4; clicks=0; camera=OFF; cloud=OFF`. Independent F12/manual takeover and finger-control not live-tested. Recovery `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`.

## C16-G6.3A — Owner Windows cursor MOVE-ONLY acceptance (2026-11-26)

**Owner native Windows evidence:** G6.3A **26/26** mock tests, G6.2 **27/27** regression tests, and G6 core **26/26** tests passed, total **79/79 tests**. After explicit typed `IZINKAN GERAK KURSOR G6.3A`, owner executed `python -m satou.control.gesture_cursor_smoke_g6_3a --move-smoke`, returning:

```text
[C16-G6.3A] completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF.
```

**Acceptance:** Fixed bounded Win32 `SetCursorPos` movement smoke was completed on owner's Windows machine after specific consent, **four move commands delivered**, no click/camera/cloud use reported. The CLI result is evidence of successful calls/checks; an independent visual claim about each cursor location or F12/manual-takeover behavior was **not supplied**. F12/takeover are covered by mocks but not yet real-world manually exercised. This does not demonstrate live finger-driven cursor movement, physical clicking, full-screen accessibility, OS-global PC/Gesture mutual exclusion or integration with Capri Chat/Voice.

**Recovery checkpoint:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Earlier G6.2/G6.1/G6/G5.2 checkpoints retained. Next isolated G6.3B must connect MediaPipe and the G6/G6.2 classifiers to an *explicitly approved* local **movement-only** cursor adapter with startup arming, bounded movement and emergency stop. Real PC/Gesture cross-process arbiter still pending.

---

## What was accepted before G6.3A

Owner G6.2 Windows log: **27/27 screen mapping tests** passed, G6 gesture core **26/26** passed; 6-frame synthetic demo returned `pointer_previews=2; hold_previews=2; pinch_candidates=1; paused=1`, OS mouse moves **0**, physical clicks **0**, camera OFF, cloud OFF. The recovery checkpoint preserves this exact acceptance. Earlier G6.1 owner MediaPipe webcam preview handled 400 actual frames and one click preview, but never controlled the OS pointer.

## Why G6.3A is separate from the webcam bridge

The next safety dependency is to prove the LOCAL Windows pointer backend works predictably before putting camera landmarks in charge of it. For this stage, physical movement follows one **fixed, short pattern**, relative to the current pointer position. There is **NO camera**, no arbitary coordinates, no GUI/AI-generated input, no drag, scroll, click, keyboard injection or cloud API. A later G6.3B, only after separate explicit acceptance, can connect MediaPipe landmarks to bounded physical movement.

## New implementation and limits

- `satou/control/gesture_cursor_smoke_g6_3a.py` imports Win32 `user32` **lazily only after CLI approval**. It uses `GetSystemMetrics` for the virtual desktop rectangle including negative monitor origins, `GetCursorPos` to detect human pointer takeover, `GetAsyncKeyState(F12)` as a global emergency stop and **only** `SetCursorPos` to move the OS cursor. No `SendInput`, mouse-button injection, clipboard or application control.
- The only accepted physical-action CLI flag is `--move-smoke`; after the warning the user must type the exact distinct approval **`IZINKAN GERAK KURSOR G6.3A`**. Any leading/trailing spaces, Ctrl+C, closed stdin or extra flag cancel. Opening/importing the Python module cannot move the OS cursor.
- Requires a valid **GESTURE-only** `ExclusiveControl` lease; OFF, PC, revoked/transitioning leases fail closed. This test uses its own process-local controller, not yet a machine-wide interprocess lock. **Exit any other live PC Control/Agent Desktop automation before opting in.**
- Relative offsets are fixed at `(16,0)`, `(24,12)`, `(8,12)`, `(0,0)` pixels, measured from the initial pointer position. The target is clamped to the current virtual screen; maximum displacement is **24 pixels horizontally and 12 pixels vertically**, at most **4 commands**. A normal successful session returns the cursor to its initial position. No mouse button is ever pressed, so no drag can occur from this tool by itself.
- Before each move and during every ~180ms rest, the driver polls F12 every 20ms and compares `GetCursorPos` to the last known expected position. If someone moves the mouse by more than 4 pixels, it stops **without attempting to take the cursor back**. If F12 is held, it stops without further movement; ESC is not necessary and window focus is irrelevant. A failed Win32 call, invalid screen or revoked lease is sanitized without retrying a movement.
- The CLI reports only `status`, a fixed reason string and number of completed moves. It never reads files, camera frames, window names, UIA content or memory. This short smoke is not a high-confidence global input safety architecture: `GetAsyncKeyState` can be limited by desktop permissions, polling is not hard-real-time, and other processes that don't share a lock may still control the cursor.
- The 26 tests in `tests/test_c16_gesture_g6_3a_cursor_smoke.py` use a fake Windows cursor; include no-approval, fixed pattern, clamping, negative monitor origin, F12 before/during, manual mouse takeover, mode switch, stop, no retry, no native click and precise CLI consent.

Official Win32 API references:
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getsystemmetrics
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getcursorpos
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setcursorpos
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getasynckeystate

## Owner Windows acceptance procedure

**Important:** preserve local untracked files, `.env.backup`, `workspace/.venv-gesture`, local models and audio manifests. Never `git clean`, `git reset --hard` or `git add -A`. Running the pure tests below does not move a mouse or open webcam.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3a-pointer-movement-smoke

# 26 new offline simulated cursor tests (no native OS movement):
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v

# G6.2/G6 and exclusive control regression:
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
```

Expected test counts for this new branch: **26 G6.3A**, **27 G6.2**, **26 G6**, **11 G1** (Windows execution pending for the new code). Do not claim they passed until owner's logs confirm.

### Optional live movement smoke — requires independent consent

Only after all new tests pass, **and only if you want to temporarily move the actual Windows cursor**: stop any Capri PC Control/gesture process and other mouse automation, move the mouse to a harmless blank area of the desktop away from drag-sensitive UI, then run exactly:

```powershell
python -m satou.control.gesture_cursor_smoke_g6_3a --move-smoke
```

Review the screen warning and type **`IZINKAN GERAK KURSOR G6.3A`** without extra spaces to authorize one fixed test. Do not run while pressing a mouse button or during important dragging work. The mouse moves four tiny increments (at most 24px to the right and 12px down), normally back to the initial position. Hold **F12** or move the mouse manually to take over. No clicks happen.

Expected successful final status:

```text
[C16-G6.3A] completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF.
```

A `stopped: emergency_f12`, `stopped: manual_pointer_takeover`, or `cursor_backend_unavailable` is a safety stop, not permission to disable checks. In emergencies you can also terminate the Python process with Ctrl+C. The program never opens a camera; no live hand tracking is involved yet.

## Next gates

**G6.3B:** integrate MediaPipe's live hand landmarks into the screen-space G6.2 mapper, then apply an independently authorized movement-only Windows adapter under a **single process-global owner** plus physical stop, speed caps and robust loss-of-hand timeout. Maintain a no-click default. Test moving one finger without opening private apps or performing any mouse clicks. The process-local CLI G6.3A lease does not solve cross-process PC/Gesture arbitration.

**G6.4:** only after G6.3B physical motion acceptance should one dummy-app pinch-click be considered, with a separate explicit consent and exactly-scoped targets. No direct click activation in G6.3A.

**G7:** integrate mode selection, real emergency-stop/watchdog, physical input ownership, and user confirmation into Capri UI/voice. Existing chat, avatar, F9/F8 mic, Supertonic, memory and S16 Groq synthetic-only privacy remain unchanged.
