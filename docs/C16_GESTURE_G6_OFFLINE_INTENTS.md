# C16-G6 — Gesture intent core, OFFLINE synthetic-only

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-offline-intent-core`
**Accepted parent:** `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126`
**Status:** **owner Windows synthetic QA ACCEPTED**: 26/26 G6 tests passed, nine-frame demo emitted 2 click previews and 0 physical clicks. The G1 log lists 11 individual `ok` results; its final summary `OK` is not visible in the captured excerpt. No real webcam, MediaPipe model, mouse, keyboard, cloud or avatar integration was enabled.

## C16-G6 — Offline Gesture Core owner Windows acceptance (2026-11-26)

Owner ran `python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v`: **26/26 tests passed** (0 failures). Synthetic demo returned exactly `frames=9; click_previews=2; move_previews=3; hold_previews=3; paused=1` and `Physical clicks=0; camera=OFF; PC Control=OFF; cloud=OFF`. The provided G1 control regression lists **11 individual `ok` tests**, followed by `Ran 11 tests`; the captured excerpt ends before the final summary `OK`, so the final G1 completion line is not confirmed in this specific log. Earlier accepted G1 baseline exists separately.

**Acceptance:** G6 synthetic-only gesture intent core and nine-frame demo **accepted**. This milestone does not demonstrate camera tracking, MediaPipe inference, pointer movement or real clicks. The recovery branch is `checkpoint/c16-gesture-g6-offline-qa-20261126`. Prior accepted G5.2 mock checkpoint and earlier G5.1/G4/G3/G2/G1 recoveries unchanged. No new device permissions, services, cloud transmission or production Capri runtime route was enabled.

**Next (separate G6.1 branch):** an explicit opt-in, bounded **local webcam preview** with MediaPipe Hand Landmarker (VIDEO mode) and OpenCV, in isolated dependencies; absolutely no OS pointer/click output. Model supplied locally, never downloaded automatically; ensure ESC stop, capture release, camera indicator, and PC/Gesture exclusivity. See [G6 design](C16_GESTURE_G6_OFFLINE_INTENTS.md).

---

## Baseline before G6

Owner G5.2 Windows ran **104/104 mocks**: G5 31/31, G5.1 27/27, G4 30/30, G3 16/16. G5 actual Notepad synthetic write was *manually visible*; G5.1 read back `observed: exact_synthetic_text; title_changed=yes`. G5.2 refactored only postwrite title handling while preserving the strict blank Notepad prewrite gate and original window-ID pinning; new G5.2 automatic postwrite success has **not** been live-tested. The accepted test checkpoint is `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126`; earlier G5.1/G4/G3/G2/G1 checkpoints remain intact.

## G6 design

`satou/control/gesture_intent_g6.py` is a **pure Python, offline-only** state machine. It imports only standard Python modules and the preexisting `ExclusiveControl`, **never OpenCV, MediaPipe, camera/device APIs, system mouse, network or user content**.

Input: one candidate hand of **21 normalized (x, y) landmarks** (matching MediaPipe Hand Landmarker output; however no MediaPipe adapter exists at this milestone), plus an explicit monotonic frame timestamp and an active **GESTURE-only** `ControlLease`.

Output: preview-only values `move_preview`, `hold_preview`, `click_preview`, `paused`, `blocked`. It returns normalized pointer coordinates only for local caller consumption. **Preview is not an input-execution token**: this module cannot click/move the OS pointer.

Rules:
1. OFF and active PC mode reject any gesture intent before landmarks are processed; pending/revoked/forged gestures leases are rejected and logical state is reset. The mock demo starts a local, isolated `ExclusiveControl`, **not** the production runtime manager.
2. Require exactly one hand (two hands means pause), precisely 21 valid finite points in normalized [0, 1] range, valid palm span, increasing timestamps; lost hand, malformed frame and long capture gap cancel any pending pinch.
3. Pointer preview uses index fingertip (landmark #8) with motion deadzone and smoothing. No cursor movement or Windows coordinate mapping occurs.
4. Pinch uses distance between thumb tip (#4) and index tip (#8), normalized by wrist (#0) to middle MCP (#9). It requires an **observed fully open hand first**, a sustained pinch (default 240 ms), a cooldown (default 650 ms), and a full release before another click preview. Threshold hysteresis avoids jitter producing repeated clicks.
5. The engine never stores camera frames, never uses a cloud model, never opens a webcam, cannot launch apps or type text, and has no automatic startup. `reset()` clears only logical state (physical input release is **future P3 runtime responsibility**).

`satou/control/gesture_demo_g6.py` offers **only** `--synthetic-demo`, with a fixed deterministic set of nine fabricated frames. It returns only event counts: expected **2 simulated click previews**, **0 physical mouse clicks**, **no camera access**. No CLI option enables webcam or mouse movement.

`tests/test_c16_gesture_g6_offline_intents.py`: **26 offline mock tests** covering explicit lease gating, PC/Gesture exclusivity, forged grants, gesture hysteresis, hold, cooldown, multiple hands, no hand, frame gaps, invalid coordinates, jitter, smoothing, no repeated click, stop/mode switch and default device isolation.

## Windows QA (no webcam, no installation needed)

Preserve owner untracked `.env.backup`, test fixtures, docs, scratch files. Never run `git reset --hard`, `git clean` or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-offline-intent-core

# Pure Python offline tests: no camera, no actual mouse/keyboard:
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v

# Synthetic preview only; no special dependencies:
python -m satou.control.gesture_demo_g6 --synthetic-demo

# Control-mode and previous PC regression:
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g5_notepad_once.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g5_1_notepad_readback.py" -v
```

**Expected after user Windows execution (PENDING):** G6 26 tests pass, synthetic demo prints `frames=9; click_previews=2`, G1 11 pass, G5 31 pass and G5.1 27 pass. These are regression *targets*, not results already observed on G6 branch. No `--write-once` or Notepad document is needed.

## Next: G6.1 real local camera observation (separate milestone)

After G6 mock acceptance:
- Isolated/compatible Python env with pinned `mediapipe` + `opencv-python`; do not change the project's working Ollama/STT/TTS package set in-place.
- Use official **MediaPipe Hand Landmarker Tasks API** with a locally supplied `hand_landmarker.task`, `RunningMode.VIDEO`, `num_hands=2` and increasing timestamps, then convert the 21 landmarks to the existing G6 classifier. No silent model download or uploading camera frames.
- Camera OFF by default; optional `--camera-preview` must show a clear consent prompt, an in-window visible indicator and ESC stop, release the webcam in `finally`, and never inject real mouse/keyboard input. Abort on camera timeout/tracking loss, permission error and conflicting PC control.
- **Only later G6.2**, after camera preview acceptance, consider a separate input adapter and one specific, explicitly authorized test click in a dummy application, with a physical emergency stop and per-session lease. Never map `click_preview` directly to system input at G6.

Official reference for 21 landmarks and video mode: https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python
OpenCV VideoCapture reference: https://docs.opencv.org/4.x/dd/d43/tutorial_py_video_display.html

## Preservation / privacy

No production Capri Chat, Voice F9/F8/F7, radial settings, Chat/All Chat, bubble placement, avatar animations, memory system, Supertonic cache or S16 privacy guard is modified. Companion cloud remains synthetic-only; real desktop/mic/camera/UIA data are **local only**. The branch is safe to test in an existing Python installation because G6 introduces **no new packages**.

**G6 acceptance requires owner QA**. Do not create a G6 accepted checkpoint or claim real gesture cursor/camera success before test evidence.
