# C16 G6.3B.4.5 — Opt-in pre-arm camera bridge (experimental Windows move-only)

**Date:** 2026-11-26
**Parent:** `feature/c16-gesture-g6-3b-4-4-prearm-stability-mock`
**Status:** implementation and offline mock tests committed; **Windows QA and physical acceptance PENDING**.

## Owner-verified inputs

Owner tested six mock suites on G6.3B.4.4: pre-arm policy **13/13**, camera-startup read-only **10/10**, idle-cursor drift **10/10**, startup takeover **5/5**, unchanged move gate **44/44**, camera bridge **33/33** = **115/115 PASS**. Four older suites (G6.3B.3, G6.3A, G6.2, G6) were NOT rerun. A previous physical real-camera trial stopped unexpectedly with `manual_pointer_takeover` on frame 1 twice while owner did not touch the mouse. Subsequent **separately consented camera/read-only diagnostic** reported `camera_open=over-15px` and `first_read=over-15px` in one of three trials, with no cursor injection. Source of external drift is unknown. An observed real F12 trial stopped `emergency_f12` after 15 moves.

## New opt-in workflow and isolated runtime boundary

The existing `--finger-move` command and its logic remain the unchanged default; it can still experience the known first-frame false-positive startup stop.

**New experimental flag:** `--finger-move-prearm`. It uses the **same exact one-session typed approval** as original:
`IZINKAN KAMERA DAN KURSOR G6.3B`.

After camera opening, it leaves the real cursor movement **OFF**, waits for valid frames and stable cursor samples via `CursorPrearmStability`, and only then constructs the *unchanged* `FingerMoveGate` at the latest stable cursor location. The transition frame is deliberately discarded. Subsequent open-hand input must acquire a **fresh anchor**; it cannot move the pointer on its first open frame. If mouse cursor shifts after pre-arm completes, the unchanged >6px takeover guard still stops movement. There is **no relaxation** of any safety tolerance.

- Pre-arm: at least 3 valid samples over 200ms with <=6px local and cumulative drift; max 1.8s until `startup_unstable`; timeout means stop **without** any movement.
- Entire session: original 12s/400-frame caps INCLUDE pre-arm; 45 moves, 12px/frame, ±120px from the newly stable start position still apply.
- F12, ESC/Q, mouse button, lease revocation, camera read failures and window close work throughout pre-arm and active phases. No clicks, drag, scroll, keys, screen capture, storage, cloud or automatic Capri integration.
- Important tradeoff: read-only cursor movement **before** arm cannot distinguish intentional human mouse input from device/OS startup drift. During pre-arm, displacement restarts stabilization instead of claiming manual takeover. Press **F12** to cancel immediately; do not confuse a stabilized cursor with proof it was not physically controlled.
- PC/Gesture exclusive lease remains only **within this process**; machine-wide cross-process arbiter G7 is still required before Capri integration.

A new offline bridge mock suite `tests/test_c16_gesture_g6_3b45_optin_prearm_bridge.py` covers opt-in consent and unchanged legacy route, startup drift before arm, no premature movement, real-gate takeover after arm, F12/button, ESC/window close, unstable timeout, and whole-session frame/time caps. The tests use fake OpenCV/MediaPipe/cursor, so neither camera nor real cursor is accessed.

## Windows validation — mandatory **before** any hardware session

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-4-5-optin-prearm-bridge

# New G6.3B.4.5 offline integration mock:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b45_optin_prearm_bridge.py" -v

# Previous six-suite regression:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b44_prearm_stability_mock.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b43_camera_startup_readonly.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b42_readonly_cursor_drift.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b41_startup_takeover_audit.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v
```

**Target: 132/132** (17 new + 115 existing); NOT verified until user Windows runs. Full older regression target is 217/217 if the earlier 85 G6.3B.3/G6.3A/G6.2/G6 tests are rerun separately.

## Manual live acceptance — separate stage, NOT automatic

**Do not run until the 132-target suite is green**, runtime flags and safety checks are reviewed, and the owner deliberately chooses another real Windows cursor trial. This command is listed for transparency, not a requested action yet:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm
```

This WILL open the webcam and, after authorization and successful pre-arm, can move the **real Windows cursor** within the same caps as G6.3B.3. Stop other PC controllers first, choose a harmless blank desktop, keep physical F12 accessible, and never auto-fill consent.

For physical QA record sanitized end reason, frames, cursor moves and whether false-positive frame-1 stops reoccur. Do not upload video, camera landmarks, coordinates, screenshots, personal files, cloud transcripts or private logs. Do not infer global interprocess exclusivity or smoothness from CLI counters.

## Rollback and preservation

For any regression, return to `feature/c16-gesture-g6-3b-4-4-prearm-stability-mock` or validated checkpoint `checkpoint/c16-gesture-g6-3b-3-162-mock-qa-20261126`. Preserve all untracked files, private .env backups, models, benchmarks and gesture virtual environment: **no `git clean`, `git reset --hard` or `git add -A`**. Do not change Satou/Capri voice, bubble, memory, model cloud privacy or PC Control pathways.
