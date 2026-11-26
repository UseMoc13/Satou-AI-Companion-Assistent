# C16 G6.3B.4 — Owner live safety acceptance (NOT YET RUN)

Date: 2026-11-26
Parent: `feature/c16-gesture-g6-3b-3-motion-quality-mock-audit`
Verified mock rollback: `checkpoint/c16-gesture-g6-3b-3-162-mock-qa-20261126`

## Owner Windows evidence — G6.3B.3 accepted (OFFLINE ONLY)

From owner-supplied Windows PowerShell output:
- `test_c16_gesture_g6_3b3_motion_quality_mock.py`: **6/6** PASS
- `test_c16_gesture_g6_3b_finger_move_gate.py`: **44/44** PASS
- `test_c16_gesture_g6_3b_camera_cursor_bridge.py`: **33/33** PASS
- `test_c16_gesture_g6_3a_cursor_smoke.py`: **26/26** PASS
- `test_c16_gesture_g6_2_pointer_mapping.py`: **27/27** PASS
- `test_c16_gesture_g6_offline_intents.py`: **26/26** PASS

Total **162/162 PASS** (6 new + 156 regression). This evidence only applies to mock tests; do not imply real webcam quality/F12/manual takeover or interprocess PC/Gesture exclusivity were proven.

## Scope

This stage gathers **one or a few deliberate owner-side physical observations** without changing production Python, pointer policy, webcam handling, cloud policy or Windows GUI integration. No click, drag, scroll, keystroke or automatic PC tool execution.

All fixed caps remain: 12s, 400 frames, 45 moves, 12px per axis per frame, max ±120px from initial cursor position; exact one-session typed consent; F12/ESC/Q; physical held mouse button and manual cursor displacement stop; tracking dropout pauses; start OFF and camera frames remain local. The process-local gesture lease is NOT system-wide PC/Gesture arbitration.

## Owner checklist: review before any real hardware run

1. Stop Agent Desktop/PC Control or competing cursor controllers first. Global interprocess arbitration is not yet enforced.
2. Save work. Position cursor in an **empty harmless desktop area**, clear of clickable or sensitive UI. There is no click capability, but uncontrolled cursor movement could interfere with normal work.
3. Keep physical F12 accessible. A separate dedicated F12 trial is needed; testing ESC alone does not certify F12.
4. Use the project's gesture virtual environment to launch one approved session; do not auto-run it. Hand frames must never be exported or uploaded.
5. If any unexpected cursor motion, focus change, or camera behavior occurs, use F12, ESC/Q, or terminate console and mark FAIL; do not disable stop checks.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-4-live-safety-acceptance

# Optional repeat of all offline mocks prior to a physical session:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b3_motion_quality_mock.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v

# Optional single owner-initiated REAL CAMERA+CURSOR movement trial:
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move
```

The CLI requires exactly `IZINKAN KAMERA DAN KURSOR G6.3B` typed for each real session; it should never be automatically supplied from any test or script.

## Acceptance report (fill ONLY from observed behavior)

| Item | Owner observation | Result |
| --- | --- | --- |
| Webcam appears and stays open during reliable open-hand tracking | pending | PENDING |
| Holding open hand still produces no uncomfortable cursor jitter | pending | PENDING |
| Slow left/right/up/down movement feels directionally correct | pending | PENDING |
| Temporary loss / small palm does not teleport cursor on return | pending | PENDING |
| F12 stops *real* camera+cursor promptly and does not resume | pending | PENDING |
| A **separate explicitly approved session**, manual mouse takeover stops and does not restore | pending | PENDING |
| No clicks, drag, scrolling or keyboard injection observed | pending | PENDING |
| No private images, screenshots, landmarks or windows sent to cloud | code boundary only; physical network audit pending | PENDING |

Only share sanitized CLI terminal summary: `status`, `reason`, `frames`, `cursor_moves`, `detected_hand_frames`, `open_hand_frames`, `unreliable_hand_frames`, `no_hand_frames`, `clicks=0`, `cloud=OFF`, plus plain-language qualitative feedback. Never share webcam images or raw private screen/window content.

## Decision after evidence

- If all qualitative items pass, checkpoint G6.3B.4 as owner-accepted physical **move-only** behavior; G7 still required for machine-wide PC/Gesture exclusion before Capri integration.
- If cursor jitters but safety stops pass, start a distinct **G6.3B.5 smoothing mock experiment** and measure stop responsiveness; do not change movement caps or enable clicks.
- If physical F12 or takeover fails, mark BLOCKED and fix stop implementation before any smoothing or broader features.
- If camera disappears unexpectedly, capture only sanitized reason/counters; diagnose timeout, hand-acquisition, camera-read failure or window visibility first.

Preserve local untracked files, private .env backups, models, benchmarks and virtual environments. Never run `git clean`, `git reset --hard` or `git add -A`. Existing S16 companion privacy, mic/voice F9/F8 confirmation, Capri chat/bubble, avatar and memory remain unchanged.
