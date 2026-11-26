# C16-G6.3B.2.1 — Correct two mock fixtures without weakening cursor safety

**Date:** 2026-11-26
**Current branch:** `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`
**Original partial/failing evidence:** `checkpoint/c16-gesture-g6-3b-2-two-mock-fail-audit-20261126`
**Status:** **test-fixture-only corrective patch committed; OWNER WINDOWS RE-RUN PENDING**. No production Python code was changed by this G6.3B.2.1 patch. No remote test runner executed the Windows tests.

## Exact owner evidence

Owner checked out `feature/c16-gesture-g6-3b-2-tracking-state-audit`, then ran:

| Suite | Owner Windows result |
|---|---|
| `test_c16_gesture_g6_3b_finger_move_gate.py` | 44 run: **43 pass, 1 fail** |
| `test_c16_gesture_g6_3b_camera_cursor_bridge.py` | 32 run: **31 pass, 1 fail** |
| `test_c16_gesture_g6_3a_cursor_smoke.py` | **26/26 pass** |
| **Total** | **100 pass / 2 fail** |

Failure A: `test_unreliable_hand_followed_by_absent_hand_still_times_out` incorrectly jumped directly from simulated `timestamp=200ms` to `1400ms`. G6.3B's existing **`MAX_FRAME_GAP_MS = 700`** safety rule rightfully returned `frame_gap` and reset the movement anchor, not `tracking_lost`. The test now supplies continuous missing-hand frames at `200, 500, 800, 1100, 1400ms`; all adjacent gaps are ≤700ms, so the existing 1.2-second *continuous* disappearance limit is tested accurately. We do **NOT** weaken the frame-gap guard to force an expected exception.

Failure B: `test_recovery_from_small_palm_never_teleports_cursor` used `hand(0.88)` then `hand(0.90)`. With default `margin_x=0.12`, both coordinates map to the clipped right edge of the screen. Zero physical movement is **correct** there. The test now uses `hand(0.68)` then `hand(0.78)`, which are interior, *open* hand positions and should yield one bounded move after the new anchor. One additional regression test, `test_recovered_hand_at_clipped_screen_edge_stays_stationary`, explicitly proves clipped positions never cause fabricated motion.

## Three separate live sessions — partial hardware validation

Following failed mocks, owner nevertheless ran the experimental G6.3B.2 real camera/Win32 cursor three times with exact typed approval:

```text
Run 1: stopped: move_limit; frames=131; cursor_moves=45; detected_hand_frames=86; open_hand_frames=86; unreliable_hand_frames=0; no_hand_frames=45; clicks=0; cloud=OFF.
Run 2: stopped: manual_pointer_takeover; frames=1; cursor_moves=0; detected_hand_frames=0; open_hand_frames=0; unreliable_hand_frames=0; no_hand_frames=1; clicks=0; cloud=OFF.
Run 3: stopped: move_limit; frames=144; cursor_moves=45; detected_hand_frames=144; open_hand_frames=144; unreliable_hand_frames=0; no_hand_frames=0; clicks=0; cloud=OFF.
```

These reports indicate real local camera sessions reached a native **45-movement cap twice**, and the third command-path outcome was a takeover stop on the other run before any attempted physical move; zero clicks were reported. **Do not claim the hand-to-cursor tracking is fully stable or acceptance-ready**: mock tests were still failing when those live runs occurred; F12, manual mouse takeover intention, position accuracy/smoothness and PC/Gesture global interprocess arbitration were not independently validated. The `unreliable_hand_frames=0` on all these runs means they did NOT reproduce the earlier suspected `hand_too_small` classification; they also do not disprove the original code-level issue. Do not weaken the takeover guard to prevent a legitimate stop.

**Risk boundary remains unchanged:** 12s / 400 frames / 45 moves; max 12 px per frame, ±120 px from cursor start; F12/ESC/Q, physical held-button stop, manual displacement stop, no button events/clicks/drag/scroll/keyboard, cloud OFF, exact typed consent, process-local exclusive GESTURE lease (not cross-process).

## New QA — tests FIRST, no camera/real cursor access

Preserve local untracked backups, `workspace/.venv-gesture`, models and audio manifests. Do NOT use `git clean`, `git reset --hard`, or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-2-1-test-fixture-alignment

# Target now 44 + 33 = 77 G6.3B.2.1 mock tests:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v

# Previously passing safety regression:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
```

**Targets, NOT yet witnessed on the corrected branch:** gate 44/44, bridge 33/33, G6.3A 26/26, G6.2 27/27, G6 26/26. The 33rd bridge test proves the monitor-edge clamping behavior that caused the old false expectation. Every suite uses fake camera/Win32 cursor backends only; **do not perform another real webcam + physical pointer trial until all mocks pass**.

If green, the next milestone is separate *qualitative* owner QA of actual cursor smoothness/accuracy, F12 and manual takeover with a harmless desktop area. Avoid repeating many bounded movement sessions just to get a bigger move count. Full PC/Gesture interprocess arbitration (G7) and any real click still remain out of scope.

## Preservation

G6.3B.2.1 edits **only the two test fixtures and their associated status/QA documents**. No production G6.3B.2 code, camera loop, Windows backend, Capri Chat/Voice/Avatar/Memory, Groq synthetic-only policy, or owner untracked files are modified.
