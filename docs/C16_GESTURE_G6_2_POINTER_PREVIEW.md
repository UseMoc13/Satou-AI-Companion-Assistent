# C16 Gesture G6.2 — Screen-space pointer preview (offline only)

**Date:** 2026-11-26
**Branch:** feature/c16-gesture-g6-2-screen-pointer-preview
**Parent recovery:** checkpoint/c16-gesture-g6-1-live-camera-qa-20261126
**Status:** **Owner Windows G6.2 mock QA ACCEPTED**: 27/27 mapper tests, G6 core 26/26, six-frame synthetic demo with 2 pointer previews, 2 holds, 1 inert pinch candidate and 0 physical mouse operations. No camera/physical cursor test is claimed. Recovery: `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`.

## Owner evidence preserved from G6.1

Owner's isolated Python 3.12.4 venv installed MediaPipe 1.2.3. Env preflight succeeded. Original G6.1 camera mocks 29 pass/1 symlink skip, G6 core 26/26, helper 17 pass/1 symlink skip. First consent with extra leading space was correctly declined. Exact approved camera session processed 400 real frames and produced one pinch click preview, stopping at the configured frame limit (not a failure), with zero physical OS clicks. ESC and indicator were not separately confirmed. Recovery branch above preserves the exact owner-verified state. OpenCV main and contrib distributions were both installed into the isolated venv; optional maintenance should leave only the contrib variant, never alter the primary Satou environment.

## New work

- satou/control/gesture_pointer_mapping_g6_2.py: **pure Python screen-space preview mapper**, no camera, OS APIs, mouse, keyboard, subprocess, files, cloud or model imports.
- Requires GESTURE-only ExclusiveControl lease on EACH mapping operation. Pending transition to PC/OFF or revoked lease raises PermissionError. Preview data alone never grants authority to actuate input.
- ScreenRect accepts a *caller-supplied* finite-size display rectangle with integer coordinates; including a negative origin for multiple-monitor virtual desktops. It does not read the real Windows screen geometry.
- MappingConfig provides bounded margin_x/y and independent inversion toggles, and clamps normalized coordinates to the selected rectangle (including its right/bottom edge). Calibration values are preliminary defaults, not calibrated to this owner's monitor.
- Only G6 preview kinds move_preview, hold_preview and click_preview are recognized. They become pointer_preview, hold_preview and **pinch_candidate**, respectively. No system click is generated. Lost hand, invalid coordinates or unsupported commands fail closed with constant status codes and no stale pointer.
- satou/control/gesture_pointer_demo_g6_2.py --synthetic-demo: six invented events on a virtual 3200x1080 rectangle with negative left origin. Expected 2 mapped pointer previews, 2 holds, 1 pinch candidate, 1 paused, zero device access.
- tests/test_c16_gesture_g6_2_pointer_mapping.py: **27 mock tests** for screen edges, negative/dual-monitor origin, inversion, margins, click separation, malformed/non-finite inputs, PC/Gesture lease separation and no native input APIs.

## Owner Windows QA — NO camera or physical mouse access

Preserve user untracked .env backups, manifests, workspaces and scripts. Do not run git clean, git reset --hard, or git add -A.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-2-screen-pointer-preview

python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m satou.control.gesture_pointer_demo_g6_2 --synthetic-demo
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_1_camera_preview.py" -v
```

Expected G6.2 **27 tests** (owner QA pending). Demo expected:

```text
[C16-G6.2] synthetic screen-space preview completed.
[C16-G6.2] frames=6; pointer_previews=2; hold_previews=2; pinch_candidates=1; paused=1.
[C16-G6.2] Webcam=OFF; OS mouse moves=0; physical clicks=0; cloud=OFF.
```

The G6.1 camera unit tests use mocks and do not access camera; a Windows symlink test may skip as previously observed. No need to repeat the real 400-frame camera preview for G6.2 test acceptance.

## Next gates (not in this branch)

**G6.3 physical cursor movement:** only after G6.2 tests and explicit separate permission; a local screen-geometry adapter must query actual desktop bounds, distinguish which monitor to target, validate the controller's global exclusive lease, and provide a **physical/emergency stop** that still works when the OpenCV window loses focus. Initial OS control should be **movement only**, with real click disabled by default; held-button releases must be guaranteed on stop/failure. No private frames/cloud. Never connect pinch_candidate directly to SendInput/SetCursorPos without a new guard.

**G7 Capri runtime integration:** process-global PC/Gesture lock and owner arbitration, explicit mode UI, real lifecycle stop acknowledgments, isolation from voice/chat/cloud, and watchdog testing. Current G6.1 local process controller is NOT a cross-process safety guarantee.

**No production Capri changes:** the new branch modifies only two preview modules, tests and docs. S16 cloud synthetic-only, Capri Chat/All Chat, Mic F9/F8, avatar, Supertonic, memory and the G5.2 Agent Desktop checkpoint remain unchanged.


## C16-G6.2 — Owner Windows offline pointer mapping accepted (2026-11-26)

Owner Windows log confirmed **27/27 G6.2 mapper tests passed**, **26/26 G6 core regression tests passed**, and deterministic six-frame demo returned **pointer_previews=2; hold_previews=2; pinch_candidates=1; paused=1**. The demo reported webcam OFF, OS mouse moves 0, physical clicks 0, cloud OFF. No real camera was run for G6.2, and NO native cursor control was tested at this stage.

**Accepted rollback:** `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`. Earlier `checkpoint/c16-gesture-g6-1-live-camera-qa-20261126` and G6/G5.2 recoveries remain unchanged. Next isolated G6.3A is a separate consented *fixed-path minimal Windows cursor movement smoke*, **not yet a hand-to-OS-mouse bridge**: keep clicks OFF, no camera use, explicit F12 emergency stop, bounded movement, and manual mouse takeover cancellation. Unified cross-process PC/Gesture ownership still pending.

---
