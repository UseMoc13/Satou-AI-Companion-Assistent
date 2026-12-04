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


## Owner real Windows session evidence — four runs (2026-11-26)

Owner checked out G6.3B.4 and invoked the existing real camera / Win32 cursor command **four separate times**, typing the exact consent phrase each time. Sanitized final summaries:

| Run | Stop reason | Frames | Actual cursor moves | Detected-hand frames | Open-hand frames | Unreliable-hand frames | No-hand frames | Reported clicks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `move_limit` | 175 | 45 | 123 | 120 | 0 | 52 | 0 |
| 2 | `session_limit` | 336 | 24 | 336 | 336 | 0 | 0 | 0 |
| 3 | `hand_not_found` | 95 | 0 | 0 | 0 | 0 | 95 | 0 |
| 4 | `session_limit` | 325 | 42 | 284 | 165 | 0 | 41 | 0 |
| **Total** | — | **931** | **111** | **743** | **621** | **0** | **188** | **0** |

Interpretation: actual local move-only cursor operations occurred in three runs (111 total recorded movements). The 45-move cap and the 12-second session cap stopped separate runs; a no-hand start stopped without moving. Zero click events were reported by this code path. Session 4's 119 detected but not open-hand frames are **not automatically classification failures**; they can be real non-open or intermediate gesture states. No raw landmarks or video were uploaded.

Warnings from LiteRT about input alignment and MediaPipe NORM_RECT/IMAGE_DIMENSIONS appeared; no `session_runtime_failed` was reported in these runs. Treat warnings as diagnostic, not proof of failure or of harmlessness across other devices.

**Status: PARTIAL REAL-HARDWARE VALIDATION, NOT G6.3B.4 ACCEPTED.** Evidence does not establish still-hand jitter, directional accuracy, small-hand recovery, a physical F12/ESC emergency-stop, separate manual physical-mouse takeover, camera-close responsiveness, or global PC/Gesture interprocess exclusion. No reports of physical system focus conflicts or screenshots/network monitoring were supplied. Do not infer smoothness from movement counts.

Next owner action should **prioritize short, separate safety-stop tests** over further movement-limit runs: first F12 while tracking is active, and then mouse takeover only after another exact single-session consent. Each must end with the expected reason (`emergency_f12` / `manual_pointer_takeover`) and no further cursor motion. If F12 fails, stop testing and investigate rather than increasing motion budgets. Also collect *text-only* qualitative feedback on stationary jitter, four directions, and re-acquisition. Do not request webcam frames, desktop captures, exact cursor coordinates or private logs.

No production source changed to record this evidence. Previously accepted offline QA: **162/162**. Parent recovery: `checkpoint/c16-gesture-g6-3b-3-162-mock-qa-20261126`.


## Follow-up: physical F12 and immediate manual-takeover stops (2026-11-26)

Owner performed three additional separately consented real Windows camera/cursor sessions on the same G6.3B.4 branch:

| Run | Stop reason | Frames | Cursor moves | Detected/open frames | No-hand frames | Reported clicks |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| 5 | `manual_pointer_takeover` | 1 | 0 | 0 / 0 | 1 | 0 |
| 6 | `manual_pointer_takeover` | 1 | 0 | 0 / 0 | 1 | 0 |
| 7 | `emergency_f12` | 35 | 15 | 35 / 35 | 0 | 0 |

**Physical F12 stop: ACCEPTED for the observed session.** Gesture-driven motion occurred (15 bounded moves), and the CLI ended with the explicit `emergency_f12` reason. This establishes real F12 polling and exit under the tested conditions, not a measured emergency-stop latency.

**Manual takeover: PARTIAL/AMBIGUOUS.** Two sessions returned `manual_pointer_takeover` immediately after the first frame with zero moves. These demonstrate an active cursor-drift safety guard, but the evidence does **not** say whether the operator intentionally moved the physical mouse or whether OS/pointer startup jitter caused a false takeover. Do not increase tolerance or suppress the guard without diagnosis.

The extra diagnostic warnings from LiteRT/MediaPipe do not by themselves show a runtime fault. The existing 162/162 offline tests remain the last reported regression baseline (not rerun after these seven physical sessions). No new code was changed for this evidence.

**Remaining before G6.3B.4 acceptance:** ask the owner whether manual mouse movement was intentional in runs 5–6; capture qualitative stationary jitter and direction/reacquisition assessment; if needed, investigate startup drift using fake/synthetic backend tests and sanitized stop classifications only. Do not record actual cursor coordinates, images or private screen data. Cross-process arbitration (G7) still blocks Capri production integration.
