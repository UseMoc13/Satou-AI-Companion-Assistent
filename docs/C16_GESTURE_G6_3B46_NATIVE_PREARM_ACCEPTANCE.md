# C16 G6.3B.4.6 — Native Windows opt-in pre-arm acceptance

**Date:** 2026-11-26
**Parent:** `feature/c16-gesture-g6-3b-4-5-optin-prearm-bridge`
**Recovery checkpoint:** `checkpoint/c16-gesture-g6-3b-4-5-132-mock-qa-20261126`
**Stage:** OWNER HARDWARE ACCEPTANCE PENDING; no real camera or cursor tests were performed in this branch by the assistant.
**Production modifications on this branch:** NONE. Documentation-only QA gate.

## 1. Windows evidence already verified on G6.3B.4.5

Owner ran exactly these seven offline suites, all passing:

| Suite | Result |
|---|---:|
| G6.3B.4.5 opt-in pre-arm bridge | 17/17 |
| G6.3B.4.4 pure stability policy | 13/13 |
| G6.3B.4.3 black camera startup diagnostic | 10/10 |
| G6.3B.4.2 idle read-only cursor diagnostic | 10/10 |
| G6.3B.4.1 startup takeover audit | 5/5 |
| G6.3B original move gate | 44/44 |
| G6.3B original camera bridge | 33/33 |
| **Seven-suite total** | **132/132 PASS** |

The four historical G6.3B.3 / G6.3A / G6.2 / G6 suites (6 + 26 + 27 + 26 = **85** tests) were not rerun on this modified runtime branch. Do not claim **217/217** unless the owner runs them too.

A physical F12 exit was previously observed with the old `--finger-move` path: `emergency_f12`, 35 frames, 15 moves. This is not proof that G6.3B.4.5 pre-arm path is physically safe. The reason for intermittent startup cursor displacement is unknown: separate read-only camera startup diagnostics showed >15px drift in `camera_open` and `first_read` in one of three runs, though the diagnostic injected no cursor movement.

## 2. Mandatory pre-native regression gate (offline only)

On Windows PowerShell, first inspect worktree and check out the docs-only acceptance branch. Preserve local untracked files and backups.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-4-6-prearm-native-acceptance

# Four historical suites not yet rerun after live-prearm bridge code change:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b3_motion_quality_mock.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
```

**Target for these four suites: 85/85 PASS.** Added to the already owner-verified 132/132 on the same code base, they would substantiate a complete **217/217** regression set. If any regression fails, STOP and report that failure before any real hardware test.

## 3. Deliberate owner-only physical acceptance (NOT automatic)

Only after the previous regression gate succeeds, after reviewing the command, and with **each real session explicitly approved by the user**. Stop PC Control, Agent Desktop cursor automation and any other pointer-moving software; cross-process exclusivity is not enforced. Save work, open harmless blank desktop, move physical mouse to an area away from clickable controls and sensitive windows, keep physical F12 accessible. The first test is limited to **one** deliberate short session; do not script multiple sessions or auto-fill consent.

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm
```

Exact one-time approval required inside the console:
`IZINKAN KAMERA DAN KURSOR G6.3B`

**WARNING: this is not read-only.** After short pre-arm stability is accepted, a valid OPEN hand can cause **real Windows cursor movement**. No clicks/drag/scroll/keyboard injection are provided by this gesture path, but moving a real cursor remains a significant system interaction.

Pre-arm safety: until stable and the next open-hand anchor, no pointer moves. Three consecutive valid cursor samples spanning >=200ms, stable cumulative radius <=6px, max 1.8s startup stability window; if still unstable stop `startup_unstable`. **During the pre-arm phase, physical mouse motion does not have reliable provenance; such movement may reset the stability window rather than cause `manual_pointer_takeover`.** The owner MUST use F12/ESC/Q to cancel pre-arm; a held physical mouse button also aborts. Once the gate arms, original >6px position takeover remains a stop. All original caps remain: maximum 12s total/400 processed frames/45 cursor moves/12px per axis per move/±120px from newly stable origin. Process-local GESTURE lease only; PC cross-process arbitration remains G7.

## 4. Manual acceptance observations and decision

| Observation | Pass condition | Status |
|---|---|---|
| Startup no immediate false takeover while hands away | no `manual_pointer_takeover` at frame 1 without physical input | PENDING |
| Startup pointer remains stationary until pre-arm completes | no pointer movement before an OPEN hand is newly acquired | PENDING |
| Hand open produces bounded sensible cursor movement | no jump, severe jitter or unexpected direction | PENDING |
| F12 interrupts active pre-arm session | observed `emergency_f12`, real cursor does not resume | PENDING |
| Physical takeover AFTER arming (separate approved session) | explicit `manual_pointer_takeover` and no cursor restore | PENDING |
| No clicks, keyboard, drag or cloud transmission | none observed or generated by this move-only command | PENDING |
| No competing agent controlled the OS cursor simultaneously | explicit operator confirmation | PENDING |

Physical observation should be provided as **sanitized end-of-session summary** only: stop `reason`, `frames`, `cursor_moves`, `detected_hand_frames`, `open_hand_frames`, `unreliable_hand_frames`, `no_hand_frames`, `clicks=0`, `cloud=OFF`, and a short human description of responsiveness. Do not share actual cursor coordinates, webcam images, RGB frames, private desktop/window contents, model file paths, per-frame landmarks, raw audio or sensitive file logs. Do not infer device source from startup drift buckets.

Expected safe reasons include `emergency_f12`, `user_stop`, `session_limit`, `move_limit`, `frame_limit`, `hand_not_found` or `startup_unstable`, each subject to operator context. A `manual_pointer_takeover` in the first frame with no intentional physical input is NOT a pass. Unexpected `session_runtime_failed`, missing F12 stop, click/drag injection or concurrent PC control are blockers: stop physical trials and investigate, do not increase motion budgets or disable stop mechanisms.

## 5. Branch policy and next stage

This G6.3B.4.6 branch records evidence only. No runtime changes, auto-launch, cloud access, global gesture enable, or Capri integration. Once owner reports physical results, choose whether to accept this isolated opt-in move-only experiment, perform a targeted mock fix for an observed regression, or proceed to **G7 cross-process arbitration** before integrating gesture with the assistant UI.

NEVER run `git clean`, `git reset --hard` or `git add -A`; retain .env backups, models, virtual environments, benchmark artefacts and all other untracked owner files. To recover prior verified code use `checkpoint/c16-gesture-g6-3b-4-5-132-mock-qa-20261126` (checkpoint branch created from same G6.3B.4.5 state; documented Windows 132/132).


## Owner Windows results — 2026-11-26

**Regression gate PASSED.** On this branch, the owner ran the four previously pending suites: G6.3B.3 6/6; G6.3A 26/26; G6.2 27/27; G6 26/26 = **85/85**. Together with 132/132 owner-verified tests on the same runtime code in G6.3B.4.5 (the G6.3B.4.6 branch adds documentation only), the complete nine-suite target is **217/217 PASS**, across the two reports; not one simultaneous unified invocation.

**Physical sessions observed for the new `--finger-move-prearm` path:**

| Trial | Consent | Result | Frames | Cursor moves | Detected/open frames | No-hand frames | Reported clicks |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: |
| 1 | exact phrase accepted | `move_limit` | 84 | 45 | 53 / 53 | 28 | 0 |
| 2 | absent / cancelled | camera OFF, mouse OFF | — | 0 | — | — | — |
| 3 | exact phrase accepted | `hand_not_found` | 107 | 0 | 0 / 0 | 104 | 0 |
| 4 | exact phrase accepted | `move_limit` | 100 | 45 | 85 / 83 | 12 | 0 |

Summary: **90 move calls** in two successful bounded live movement trials, another valid hand-not-found stop with zero moves, and one properly rejected/cancelled consent. All three approved live trials report clicks=0 and cloud=OFF. **No first-frame `manual_pointer_takeover` was observed** in these specific pre-arm trials, which supports but does not fully prove the fix for the prior intermittent startup false positive. Camera device and MediaPipe appeared functional under these runs; no per-frame visual smoothness or directional accuracy evidence was supplied.

**Acceptance disposition: PARTIAL NATIVE ACCEPTANCE.** Offline regression 217/217 PASSED, bounded pre-arm real movement observed twice, zero-click and consent cancel paths observed. Still PENDING: operator's qualitative response on jitter/direction, **physical F12 during new pre-arm mode** (old mode F12 previously passed but does not substitute), and **intentional mouse takeover AFTER the gate has armed**. Manual takeover DURING the new pre-arm phase intentionally restarts stability rather than necessarily stopping; explain this before physical tests. Cross-process arbiter G7 remains pending. No runtime code modified when recording these observations.

Next safest test order: (1) one separately consented `--finger-move-prearm` session pressing physical F12 deliberately during warmup or active movement, confirm `emergency_f12`; (2) only if F12 passes, a separate consented session with deliberate mouse movement AFTER visible active hand motion, confirm `manual_pointer_takeover`; never automate either test, never autofill consent, and never test with sensitive windows or another cursor controller active. If F12 fails, stop. Do not increase caps/tolerance or release automatic Capri integration on current evidence.
