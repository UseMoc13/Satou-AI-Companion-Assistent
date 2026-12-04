# C16 G6.3B.4.2 — Read-only startup cursor drift diagnostics

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-3b-4-2-readonly-cursor-drift-diagnostic`
**Parent:** `feature/c16-gesture-g6-3b-4-1-startup-takeover-audit`
**Status:** implementation + 10 mock tests committed; owner Windows QA pending.

## Evidence and exact remaining problem

Owner verified G6.3B.4.1 **5/5** new startup mock tests, **44/44** original gate and **33/33** camera bridge — **82/82** on the 4.1 branch. Earlier G6.3B.3 six-suite baseline **162/162**, not rerun together with the new 4.1 tests. Two physical sessions stopped `manual_pointer_takeover` on frame 1 with 0 moves and no hand; owner explicitly confirms **no intentional mouse movement**. A separate physical F12 test stopped `emergency_f12` after 35 frames and 15 movements. The first-frame takeover source is still unknown.

## Design

A **separate optional console command** observes `GetCursorPos` (read-only) 25 times over approximately one second, after exact typed consent. It emits only a coarse bucket (0–2, 3–6, 7–15 or over 15 px), whether the six-pixel threshold was crossed, and number of samples. It never exposes or saves raw cursor coordinates. No camera, MediaPipe, real mouse movement, OS input writing, screenshot, clipboard, file persistence, cloud, avatar, chat, voice or memory. On failure output is sanitized.

**Important limitation:** this standalone observation tests idle cursor drift, not startup while an OpenCV window opens. A clean result does **not** disprove the earlier first-frame drift. No device-level origin is claimed. Results are evidence to decide whether a closer, explicitly approved camera-startup read-only observation is justified.

Production G6.3B movement code, six-pixel takeover tolerance, physical F12, approval phrase and existing 12-second / 400-frame / 45-move / 12px-per-step / 120px-from-start limits remain unchanged.

## Owner Windows QA — mocks first

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-4-2-readonly-cursor-drift-diagnostic

python -m unittest discover -s tests -p "test_c16_gesture_g6_3b42_readonly_cursor_drift.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b41_startup_takeover_audit.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b3_motion_quality_mock.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
```

**Target 177/177** across all eight test files, not yet witnessed on this new branch.

## Optional explicit read-only cursor observation

Only after the mock gate is green. Leave mouse and touchpad untouched for the approximately one-second observation:

```powershell
python -m satou.control.gesture_cursor_drift_g6_3b42 --inspect-cursor
```

Consent phrase exactly: `IZINKAN DIAGNOSTIK KURSOR READ ONLY`.

Expected sanitized sample output:

```text
[C16-G6.3B.4.2] ok; drift=0-2px; over_6px=false; samples=25; camera=OFF; moves=0; cloud=OFF.
```

This example is NOT an observed result. A drift >6px without manual mouse movement means idle cursor is not stable; this alone does not identify its source. A drift <=6px means only that this one-second, no-camera baseline was stable, not that camera startup is safe.

## QA boundary

Do not re-run the real `--finger-move` loop merely for more movement counts while early takeover is unexplained. Do not reduce F12 or mouse takeover protection, increase the tolerance, capture user screen or camera images, or link to PC Control until the drift source is better characterized. Preserve all local untracked owner files and virtual environments; no `git clean` or destructive reset. G7 cross-process arbitration remains pending.
