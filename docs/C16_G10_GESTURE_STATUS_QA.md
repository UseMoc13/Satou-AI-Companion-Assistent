# C16 G10 — Capri Gesture Status & Permission Contract (offline)

**Date:** 2026-11-26
**Parent:** `feature/c16-g7-g8-safe-pointer-foundation`
**Rollback checkpoint:** `checkpoint/c16-g7-g8-277-offline-f12-native-20261126`
**Status:** G10 pure local status contract + 21 new offline tests committed; Windows **298/298 not yet verified**; Capri UI integration **NOT IMPLEMENTED**.

## Confirmed evidence at parent baseline

The owner ran all 17 G6–G9 curated suites on Windows: **277/277 PASS**. The original, synthetic-only G8 benchmark reported stationary RMS jitter of 2.58px before filter and 0.34px after filter on 180 artificial samples, and endpoint lag 37px. These are not physical smoothness measurements.

Three additional **individually approved real webcam + cursor sessions** on G7's cooperative-lock enabled (but smoothing OFF) `--finger-move-prearm` CLI:
- `emergency_f12; frames=63; cursor_moves=9; open_hand_frames=60; clicks=0; cloud=OFF` — observed physical emergency stop after motion.
- `manual_pointer_takeover; frames=37; cursor_moves=17; open_hand_frames=26; clicks=0; cloud=OFF` — the stop path worked, **but cause attribution is not possible from terminal counters**; owner should confirm whether manual input was deliberate before accepting this specific criterion.
- `move_limit; frames=141; cursor_moves=45; open_hand_frames=85; clicks=0; cloud=OFF` — stop on configured cap.

No frames or coordinates were uploaded or stored by the assistant.

## G10 new work

`satou/control/gesture_status_g10.py` is an **in-memory, output-only** lifecycle representation for a future Capri status indicator:

```text
OFF
  + explicit permission + valid GESTURE lease + held G7 lock
     => PREARM
PREARM + cursor stable => WAITING_HAND
WAITING_HAND + fresh open hand anchor => ARMED
ARMED + bounded gate move => MOVING
ARMED/MOVING + tracking lost or hand not open => PAUSED
PAUSED + new open-hand anchor => ARMED
ANY ACTIVE STATE + F12/held-button/lease stop => STOPPED
STOPPED + confirmed device cleanup and lock release => OFF
```

The public `GestureStatusTracker` makes **no** OS/camera/keyboard/mouse/network calls and does **not** itself prove or grant permission. All real consent/lease/motion rules remain with the old authoritative controller. The `begin` API accepts only trusted booleans from the future local adapter, never a chat message or cloud model. It refuses invalid or unexpected transitions. All output is whitelisted status/reason flags, without coordinates, system window titles, camera images, hand landmarks, UIA data, user text, raw exceptions, paths or credentials. Stopped sessions cannot resume without a separate cleanup confirmation. A snapshot is a display hint only, not a capability token.

21 new synthetic unit tests cover startup permission/lease/lock denial, hold and tracking pause, fresh anchor, F12, mouse takeover, safe JSON, invalid/out-of-order signals, no native actuator and release-gated reset. All 277 older tests remain in the allowlisted offline runner, now extended to **298 expected tests in 18 suites**.

**Scope boundary:** UI (WPF/WinForms/Capri dock) binding and real runtime event wiring are intentionally not enabled in this branch, to avoid creating an untested path where UI state could accidentally grant OS input. The exact status-to-runtime event mapping needs separate review and Windows validation. Cloud Capri must receive only synthetic dialogue, never camera frames, screen or private context.

## Checkout and one-command validation (Windows PowerShell)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g10-local-gesture-status-contract

# One command, 18 curated offline suites, no webcam or Windows cursor control.
python -m satou.control.gesture_qa_bundle_g9 --offline

# Optional diagnostic: isolated 21-case status QA.
python -m unittest discover -s tests -p "test_c16_g10_local_gesture_status.py" -v
```

**Target:** 298/298 PASS; not confirmed yet. If failure, send output for correction and do not proceed to physical G8 tests.

## G8 native acceptance (separate, only after 298 QA)

The G8 filter is opt-in and unverified on a physical webcam. Only an owner-initiated, single, explicitly consented trial on a harmless blank desktop after closing other input agents:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm-smooth
```

**CAUTION: actual webcam and actual Windows cursor movement, NOT read-only.** Never auto-fill `IZINKAN KAMERA DAN KURSOR G6.3B`, never auto-run repeatedly. Keep F12 accessible and do not test near dangerous UI. Observe manually: startup stabilization, lag/precision, jitter while hand steady, right/left and up/down response, stop by F12, no clicks. `mouse_button_held`, `manual_pointer_takeover`, `emergency_f12`, `move_limit` and `session_limit` remain possible terminal results. The G7 OS lock does not exclude non-cooperating apps.

**Next development after acceptance**: local adapter that projects real process events into G10 status for Capri dock using explicit `OFF/PREARM/WAITING_HAND/ARMED/PAUSED/STOPPED` and disables launching concurrent PC actions. It must be verified against actual UI application lifecycle, including crash/restart and Windows focus transitions, before automatic integration.

**Preserve owner files:** no `git clean`, `git reset --hard`, `git add -A`, force push, .env changes, model moves, screenshot/cloud uploads or app-wide gesture auto-start.
