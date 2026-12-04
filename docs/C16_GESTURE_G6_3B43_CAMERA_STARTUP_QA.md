# C16 G6.3B.4.3 — Camera startup cursor drift phase audit

**Date:** 2026-11-26
**Parent:** `feature/c16-gesture-g6-3b-4-2-readonly-cursor-drift-diagnostic`
**Status:** 10 new offline tests and opt-in diagnostic committed, Windows validation **PENDING**.

## Owner evidence

On G6.3B.4.2, Windows owner reported 10/10 new tests + 5/5 earlier startup audit + 44/44 finger movement gate + 33/33 camera bridge = **92/92 PASS**. Three separately consented no-camera read-only samples each returned `drift=0-2px; over_6px=false; samples=25`. These demonstrate idle stability only, not camera-startup stability.

Earlier owner explicitly confirmed that two real sessions stopped `manual_pointer_takeover` on frame 1 while they did **not** touch the mouse. Another real session ended with `emergency_f12` after 15 cursor moves. Avoid crediting F12 with eliminating false-positive startup takeover.

## Diagnostic design

`satou.control.gesture_camera_startup_drift_g6_3b43` is a **separately approved, single-shot** read-only experiment. It samples cursor positions in volatile memory while performing the following phases:

1. `baseline`: before opening camera, a 120ms idle sample;
2. `camera_open`: immediately after opening a local camera (OpenCV DSHOW);
3. `first_read`: after the first successful camera frame (up to 3 reads);
4. `preview`: after displaying a **black placeholder**, never an actual camera image.

Output comprises only coarse per-phase pixel displacement buckets `0-2px`, `3-6px`, `7-15px`, `over-15px` or `unknown`. Raw coordinates never leave process memory and are not saved. No MediaPipe/model inference and **no SetCursorPos, button, keyboard, click or gesture tool invocation**. The camera is released and the black preview is destroyed on exit. This observes OpenCV camera startup alone; even a clean result **cannot disprove** cursor changes when MediaPipe is initialized or the real finger-move application runs.

The original production movement gate, 6px takeover guard, F12, exact finger-move consent and movement caps remain unchanged. No auto-run, cloud, screenshots, persistence, avatar/chat/memory changes, or cross-process ownership changes.

## Windows mock QA FIRST

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-4-3-camera-startup-readonly-audit

python -m unittest discover -s tests -p "test_c16_gesture_g6_3b43_camera_startup_readonly.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b42_readonly_cursor_drift.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b41_startup_takeover_audit.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v
```

**Target: 102/102** for these five suites (10+10+5+44+33), not verified yet. Full earlier eight-suite baseline target: **187/187** including new ten tests, not yet rerun.

## OPTIONAL real read-only camera diagnostic — only if mocks green

This command **opens the local camera briefly**, though it displays only a black placeholder. Close other webcam clients; do not share webcam frames.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_camera_startup_drift_g6_3b43 --camera-startup
```

User must type exact approval for **one** session:

`IZINKAN KAMERA READ ONLY G6.3B.4.3`

Share only status and coarse phase buckets. If `camera_open`, `first_read` or `preview` exceeds 6px without touching the mouse, note the phase; don't infer whether OpenCV, the OS, driver, touchpad, or another application caused it. If stable in all four phases, a subsequent *separately scoped MediaPipe-startup-only diagnostic* may be warranted. Do not re-run finger-movement sessions just for a larger count.

## Preservation

No `git clean`, `git reset --hard` or `git add -A`; retain local .env backups, models, untracked resources and gesture virtual environment. Keep previous checkpoint `checkpoint/c16-gesture-g6-3b-3-162-mock-qa-20261126` intact. G7 interprocess exclusivity and Capri production integration remain pending.

## Windows owner acceptance results — 2026-11-26 (read-only)

Owner checked out this exact branch and ran five suites successfully: G6.3B.4.3 **10/10**, G6.3B.4.2 **10/10**, G6.3B.4.1 **5/5**, G6.3B gate **44/44**, camera bridge **33/33**, total **102/102**. The remaining historical G6/G6.2/G6.3A/G6.3B.3 suites were not rerun in this log; do not claim 187/187.

Owner then ran three separate opt-in real camera, READ-ONLY diagnostics:

| Session | baseline | camera_open | first_read | preview | Result |
| --- | --- | --- | --- | --- | --- |
| 1 | 0-2px | 0-2px | 0-2px | 0-2px | completed: sampled |
| 2 | 0-2px | 0-2px | 0-2px | 0-2px | completed: sampled |
| 3 | 0-2px | **over-15px** | **over-15px** | 0-2px | completed: sampled |

All showed moves=0, clicks=0, cloud=OFF from the diagnostic. The two >15px **relative phase changes** in run 3 are not a cumulative or absolute pointer position report. They demonstrate intermittent external pointer movement during camera initialization/first read even without this diagnostic sending cursor move events, and offer a plausible explanation for the earlier *frame=1 manual takeover false positives* (owner said physical mouse was untouched in those earlier trials). **No source/device attribution is possible from these bucketed observations.** The current production gate records its initial cursor position after camera open and before the first successful frame, so a displacement during first_read can exceed its 6px guard before any gesture motion.

**Disposition: G6.3B.4.3 READ-ONLY QA ACCEPTED; G6.3B.4 physical movement acceptance still PARTIAL/BLOCKED for intermittent false-positive startup stops.** Next milestone should be a pure mock, safety-bounded *pre-control cursor stabilization* proposal. It must make clear that movement BEFORE gesture input is armed is not necessarily intentional mouse takeover and must never ignore movement AFTER the gate is armed. F12, held-button abort, no native click events and user consent must remain authoritative. Do not alter G6.3B production on this evidence alone; mock gate first, then review the safety tradeoff before a real camera retry.
