# C16 G6.3B.3 — motion-quality mock audit and Windows acceptance

Date: 2026-11-26
Branch: `feature/c16-gesture-g6-3b-3-motion-quality-mock-audit`
Parent: `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`

## Baseline actually observed

Owner Windows report: G6.3B movement gate **44/44**, camera bridge **33/33**, G6.3A regression **26/26**; **103/103** passed on the parent branch. This does not establish the optional G6.2/G6 offline regressions or physical F12, smoothness, and global PC/Gesture exclusion. Earlier real trials reached 45 movements twice, with 0 reported clicks, and one immediate manual takeover stop; these are partial observations, not a quality acceptance.

GitHub parent comparison against G6.3B.2 tracking audit showed only test and documentation changes (7 commits), no G6.3B production changes.

## Purpose of this branch

Add six **offline-only** characterization tests to pin down behavior before attempting smoothing or responsiveness changes:

- Sub-3-pixel preview jitter does not issue movement.
- A large spike cannot exceed the existing 12 px/axis movement step.
- Rapid alternation remains bounded; importantly, this is **not** proof of smooth cursor behavior.
- Invalid small-hand geometry clears the anchor; re-acquisition cannot jump.
- F12 stops during jitter and cannot resume motion.
- Manual mouse displacement after one movement stops permanently.

No changes to production policy, movement caps, window/desktop operations, camera capture, CLI, voice, avatar, memory, privacy boundaries or .env. No click/drag/scroll injection. GESTURE arbitration remains process-local.

## First: owner Windows offline QA

From repository root after ensuring existing untracked files are preserved:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-3-motion-quality-mock-audit

python -m unittest discover -s tests -p "test_c16_gesture_g6_3b3_motion_quality_mock.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
```

Target (not yet run on this new branch): **6 + 44 + 33 + 26 + 27 + 26 = 162** passing tests. No camera or real cursor is used by these suites. If any test fails, do not proceed to physical trials. Preserve all local untracked files, .env backups, model files and gesture virtualenv: never use `git clean`, `git reset --hard` or `git add -A`.

## Separate, OPTIONAL owner-side physical QA (only after green mocks)

One short session in a harmless empty desktop area with PC Control/Agent Desktop and other pointer drivers stopped, after separate exact typed consent:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move
```

Check and report only qualitative observations:

1. Hold a visible **open** hand still: does cursor remain steady or visibly jitter?
2. Move index finger slowly left, right, up and down: is cursor movement direction consistent and comfortable within the intentionally small ±120 px range?
3. Partially obscure hand and return it: no teleport or unexpected movement during recovery.
4. Press **F12** with the other hand (or ESC/Q): camera and cursor control stop; no unexpected extra cursor movement.
5. In a distinct explicitly approved trial only, manually move physical mouse while cursor is under gesture control: manual takeover ends session, no cursor restoration, no retry.

Do **not** increase movement caps, grant clicks or change tracking thresholds solely for convenience. Do not share video, frames, landmark coordinates, screenshots, private window titles or exact cursor positions. The minimal sanitized `reason` and aggregate counters plus observations suffice.

## Acceptance and next work

Treat G6.3B.3 as **pending** until six new tests and regressions are run and reviewed. If mock tests pass but cursor is jittery, next change should be a **separate fail-closed, test-first smoothing experiment** with explicit latency and stop-behavior tests; do not alter the existing accepted behavior in place. Physical F12 and manual mouse takeover must be verified before linking gesture control to Capri runtime. G7 must solve cross-process PC/Gesture arbitration before production integration.

Rollback reference: parent `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`. Keep older checkpoints intact.
