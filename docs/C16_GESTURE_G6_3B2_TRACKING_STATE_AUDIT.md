> **New owner QA follow-up (2026-11-26):** 44 gate mocks had 1 failed expectation (frame gap >700ms), 32 camera mocks had 1 failed expectation (fingertip coordinates clipped at right edge). Real camera sessions reported 45, 0 (manual takeover), 45 bounded mouse moves, with 0 physical clicks. The *test-only* corrective branch is `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`; 77 G6.3B mocks are pending rerun. [Read fixture QA](C16_GESTURE_G6_3B21_TEST_FIXTURE_QA.md). Existing G6.3B.2 source is preserved at `checkpoint/c16-gesture-g6-3b-2-two-mock-fail-audit-20261126`.

# C16-G6.3B.2 — Differentiate visible-but-unreliable hand from actual tracking loss

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-3b-2-tracking-state-audit`
**Baseline recovery:** `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126`
**Status:** incremental classifier safety fix and **76 offline mock tests** (**44 gate + 32 fake-camera bridge**) committed, **OWNER WINDOWS QA PENDING**. No new camera/session/real OS mouse action was performed by the assistant.

## Windows owner evidence accepted before this change

Owner G6.3B.1 ran all **89/89 tests** successfully: 37 pure gate, 26 fake camera-to-Windows bridge, and 26 G6.3A regression. Two separately authorized live, local MediaPipe sessions produced:

```text
Trial 1: stopped: move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0; cloud=OFF.
Trial 2: stopped: tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0; cloud=OFF.
```

The previous **4-frame startup closure was resolved**, and the two runs delivered **89 bounded Win32 cursor move commands in total**, with zero clicks. **This is a partial live movement validation**, not proof that the cursor was smooth/accurate, F12/manual takeover physically worked, or global PC/Gesture arbitration was secure.

## Audited failure mode

Inside G6.3B.1, `gesture_finger_cursor_g6_3b.py` previously mapped ALL `GesturePreview(kind="paused"|"blocked")` into `PixelPreview("paused", "tracking_lost")`. However, the G6 core also emits `GesturePreview("paused", "hand_too_small")` when exactly one 21-landmark hand is visible but the normalized wrist-to-middle-MCP span fails the configured geometry threshold. This should freeze cursor motion, but **should not falsely claim the hand has disappeared**. Repeating that false loss for 1.2 seconds causes an unwanted `tracking_lost` session exit, consistent with the second trial's `detected_hand_frames=136` and `open_hand_frames=77`.

The log does **not** include the classifier's original per-frame reason, so this remains a code-grounded **likely cause, not definitively established source** of the observed stop. This branch adds **only aggregate counters**, no frames, screenshots, coordinates or personal data, to distinguish the cases at next QA.

## Specific fix

- In the runner, a single 21-point hand yielding `paused: hand_too_small` is translated to a new, distinct `PixelPreview("paused", "hand_unreliable")`.
- The pure `FingerMoveGate` treats `hand_unreliable` as **tracked but NOT permitted to move**. It resets the old anchor and any false loss timer. **The next qualified open-hand frame re-arms without a jump**, and only a following qualified moving frame may call `SetCursorPos`.
- Actual `no_hand`, multiple hands, invalid landmarks and tracking gaps still enter the existing fail-closed `tracking_lost` path with its **1.2-second post-acquisition timeout** (and 3.5-second first-hand grace). Three consecutive failed camera reads still end the session; no rule was disabled.
- User-facing CLI retains `detected_hand_frames` and `open_hand_frames` and adds sanitized **integer-only** `unreliable_hand_frames` and `no_hand_frames` counters. They do not reveal any camera image, landmark, desktop position or private content.
- **All fixed limits unchanged:** 12 seconds, 400 frames, 45 actual cursor moves, 12 pixels per frame, ±120 pixels from the start, F12 stop, physical button held stop, human mouse takeover stop, and one separately typed `IZINKAN KAMERA DAN KURSOR G6.3B` approval. Click/drag/scroll/keyboard injection remain unavailable. Off/PC/invalid GESTURE lease still fail closed.
- **Production status unchanged:** not wired to Capri Chat, avatar, voice, model or tools; the GESTURE lease remains *process-local*, not a machine-wide arbiter. All real camera data remains local; no cloud API calls.

## New offline tests

`tests/test_c16_gesture_g6_3b_finger_move_gate.py` now contains **44** policy tests: ineligible hand freezes cursor even for many frames, F12/button/timeout protections stay, true missing hand still expires, and rearming after ineligible geometry cannot teleport the cursor.

`tests/test_c16_gesture_g6_3b_camera_cursor_bridge.py` now contains **32** camera bridge mocks: a 21-landmark *small-palm* fake input does not falsely close the session; invalid/absent hand still stops; transition back to valid open-hand restarts safely; the CLI returns aggregate counters; F12 works during a geometry pause. Both suites use fake camera and fake cursor — **no hardware required and no real mouse input**.

## Owner Windows QA (first, NO live camera or pointer)

Preserve all existing untracked owner files, local model, existing `workspace/.venv-gesture`, and sensitive configuration backups. Do not use `git clean`, `git reset --hard`, or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-3b-2-tracking-state-audit

# New tests, offline: expect 44 + 32
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_finger_move_gate.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_3b_camera_cursor_bridge.py" -v

# Previous acceptance regression suites:
python -m unittest discover -s tests -p "test_c16_gesture_g6_3a_cursor_smoke.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_2_pointer_mapping.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
```

**Targets not yet measured by owner**: 44 G6.3B.2 policy, 32 G6.3B.2 bridge, 26 G6.3A, 27 G6.2, 26 G6. All mock tests should be completed before an optional physical run.

## OPTIONAL single physical movement session after mocks pass

Only if the owner explicitly wants to perform another **limited real** trial. Shut down Agent Desktop/PC Control and competing mouse controllers (cross-process exclusivity is still NOT enforced). Position cursor on harmless desktop area, release mouse buttons, keep F12 accessible.

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move
```

Exact user approval (no extra whitespace): `IZINKAN KAMERA DAN KURSOR G6.3B`. Show one hand and gently move the index finger. A small palm / partially obscured hand should freeze cursor but **not immediately close the camera**, provided physical stop is not triggered. F12/ESC/Q can end the session. No clicks will be generated. Hard caps still end automatically. Share **only** the final sanitized output, for example `frames=...; cursor_moves=...; detected_hand_frames=...; open_hand_frames=...; unreliable_hand_frames=...; no_hand_frames=...; clicks=0`. Never share camera frames or private background images.

**If `tracking_lost` persists with `unreliable_hand_frames=0` and `no_hand_frames=0`, investigate other causes such as invalid landmark geometry or multi-hand detection; do not automatically increase safety timeouts.** If cursor does not track smoothly, evaluate calibration/jitter in a separate mock-gated milestone before enabling wider physical control.

## Stop/acceptance boundary

A passing G6.3B.2 mock suite proves only the **classification and safety rules** in simulation. Live acceptance requires owner evidence of stable real camera-to-cursor movement without unintended clicks, and F12/manual takeover acceptance still needs a dedicated physical verification before any production Capri integration. Revert safely to the checkpoint above if the experiment regresses.
