# C16 G6.3B.4.4 — Pre-arm cursor stabilization, OFFLINE prototype

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-3b-4-4-prearm-stability-mock`
**Parent:** `feature/c16-gesture-g6-3b-4-3-camera-startup-readonly-audit`
**Status:** pure prototype + 13 synthetic mock tests committed; owner Windows verification PENDING. **NOT integrated into real camera-to-pointer workflow.**

## Ground truth from owner

G6.3B.4.3 verified five Windows suites: 10/10 (camera startup diagnostic), 10/10 (idle drift), 5/5 (first-frame takeover), 44/44 (move gate), 33/33 (camera bridge) = **102/102 PASS**. Three separate consented read-only camera startup trials showed two completely stable four-phase readings and a third with `camera_open=over-15px`, `first_read=over-15px`, while `baseline` and `preview` stayed 0–2 px. Diagnostic reported `moves=0; clicks=0; cloud=OFF`.

Because current real `FingerMoveGate` captures initial cursor position after camera opening but before `cap.read()`, any cursor shift during first read may trigger a first-frame `manual_pointer_takeover` without intentional mouse contact. This matches—but does not prove—the cause of the operator's two earlier frame-1 false-positive stops. Neither camera/driver nor a specific OS process can be attributed from this evidence.

## Mock-only design proposal

`satou/control/gesture_prearm_stability_g6_3b44.py` has **no camera, Win32, mouse, keyboard, storage, network or cloud imports**. Its `CursorPrearmStability` receives only trusted bounded coordinates, timestamps and explicit boolean F12/button signals from a future controller. It never calls `SetCursorPos`, and a ready decision alone grants **no gesture control**.

During the **pre-control, movement-OFF period only**, a relative >6px cursor change restarts a short stability window rather than incorrectly attributing user intent. A candidate is ready after at least **3** consecutive stable observations spanning **200ms**, with a hard **1.8s startup-stability cap**; these are experimental QA constants, not approved production tuning. F12/button held, malformed cursor/timestamp and timeout fail closed. `ready` is terminal; a future controller would then construct the **unchanged** `FingerMoveGate` at the newly stable cursor origin, only after reaffirming explicit permission, GESTURE mode lease, and a fresh open-hand anchor. The existing gate must still stop on >6px manual displacement after arming, without retries/restoration.

**Critical tradeoff:** without a trustworthy indication of human-generated mouse input, a move *before* arming might be human rather than a driver-induced shift. This prototype does **not** identify source. Future integration must make the boundary explicit to the operator, show clear no-control/armed states, validate stop intent, and not enable gesture motion automatically just because stability was achieved. A user can always terminate with F12; no clicks are available. Do not ship or enable until separate design/security review and live Windows QA.

13 mock tests cover: stable baseline, two startup jumps, cumulative creeping drift, small jitter, continuous drift timeout, F12, held mouse buttons, invalid input/time/coordinates, and a post-arm integration mock proving an intentional cursor displacement remains `manual_pointer_takeover`. Tests use fake devices and do not open the camera.

## Owner Windows QA (safe, no webcam, no cursor movement)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-4-4-prearm-stability-mock

python -m unittest discover -s tests -p "test_c16_gesture_g6_3b44_prearm_stability_mock.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b43_camera_startup_readonly.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b42_readonly_cursor_drift.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b41_startup_takeover_audit.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v
```

Target: **115/115** (13 new + 102 previous), **not yet verified** on this branch. Full nine-suite suite total would be **200/200** if older G6/G6.2/G6.3A/G6.3B.3 regressions are also rerun; not claimed.

## STOP and release gates for future integration

Before touching real cursor code, future milestone must prove that no input occurs before pre-arm completes, F12 interrupts during initialization and during warmup, physical button stop works, no raw coords leak into console, lease revocation interrupts startup, the time/frame/move caps still apply to *entire* session, post-arm physical mouse displacement stops within next poll, and the user can cancel without automatically arming on a transient stationary interval. A raw cursor position change is **not** proof of manual user takeover; do not weaken the existing gate globally to avoid the false-positive reports.

No changes to `gesture_finger_cursor_g6_3b.py` or `gesture_finger_move_gate_g6_3b.py` in this branch. Restore from `checkpoint/c16-gesture-g6-3b-3-162-mock-qa-20261126` if later experiments regress. Keep local models, private .env backups and untracked files: no `git clean`, `git reset --hard` or `git add -A`. Global PC/GESTURE interprocess arbitration (G7), actual click and Capri runtime integration remain out of scope.
