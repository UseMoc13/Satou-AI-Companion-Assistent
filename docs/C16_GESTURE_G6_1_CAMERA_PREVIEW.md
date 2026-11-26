# C16 Gesture G6.1 — Opt-in LOCAL webcam landmark preview

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-1-local-camera-preview`
**Accepted parent:** `checkpoint/c16-gesture-g6-offline-qa-20261126`
**Status:** code + **30 mocked tests** committed. **Owner Windows G6.1 QA pending**; **no camera has been opened by the assistant** and no real tracking or mouse control has been verified.

## Why this stage

G6 offline landmark core owner Windows QA passed **26/26 tests** and a 9-frame deterministic demo, with 2 simulated click previews, 0 physical mouse clicks, camera OFF and cloud OFF. The owner-provided G1 log showed 11 individual `ok` results and `Ran 11 tests` but truncated before final summary.

G6.1 connects the same pure G6 intent state machine to MediaPipe Hand Landmarker Tasks (VIDEO mode) and OpenCV camera preview. **The preview never injects clicks, pointer movement, scrolls, keyboard input or app actions.** The webcam and model are not started during Capri runtime startup, module import, ordinary tests or synthetic demo. This is a separately invoked, opt-in **preview only** stage.

## Implementation and strict controls

- New optional module `satou/control/gesture_camera_g6_1.py`; the ONLY accepted CLI invocation is `--camera-preview`. Before any webcam/module loading it displays a privacy warning and asks for the exact typed approval **`AKTIFKAN KAMERA G6.1`**.
- Valid process-local GESTURE-only `ExclusiveControl` lease is required. A PC-mode or revoked lease is denied. **Important:** this test has its own process-local controller, so it does not yet prove global exclusivity with another simultaneously running Capri/Agent Desktop process. **Close any existing PC automation session before starting the preview.** Unified process ownership comes later.
- MediaPipe and OpenCV imports occur **only after approval** and after validating a fixed local `.task` model file, never on import. The model must be manually placed at `workspace/models/hand_landmarker.task` (the existing `workspace/` is Git-ignored); no model download takes place in code.
- Use `mp.tasks.vision.HandLandmarker` in `VIDEO` mode, `num_hands=2`, monotonically increasing timestamps, local RGB frames; convert the returned 21 normalized points into `GestureIntentPreview.evaluate` with explicit lease check.
- Camera is **fixed to index 0**, max **45 seconds / 400 frames**, no file/network operations. It displays `CAMERA ACTIVE - LOCAL PREVIEW ONLY` and `ESC / Q TO STOP` inside the OpenCV preview; also stops when preview window is closed. A small marker previews fingertip movement; `click_preview` only displays a label and does **not** actuate mouse/keyboard.
- No hands, malformed hands, more than one hand, lost frame and revoked lease reset/stop safely in the original G6 core. Three consecutive camera read failures terminate session. Resource release in `finally` calls `capture.release()`, `destroyWindow()`, and logical engine `reset()` even after a runtime error.
- Output contains **constant status reason + counts only** (`frames`, `click_previews`). No frames, landmarks, pictures, personal content, raw errors, camera device details, captured screenshots or data are logged, saved or sent to an AI/cloud provider. Viewing the camera in the local preview is intentional after consent.
- This stage does **not** implement persistent hotkeys, actual PC/gesture process arbitration, GUI configuration, or real input; that is future G6.2/G7 after explicit separate approval.

**Relevant official sources:**
- Hand Landmarker Python API, VIDEO mode: https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python
- Google official Hand Landmarker model asset (float16): https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
- OpenCV VideoCapture + release: https://docs.opencv.org/4.x/dd/d43/tutorial_py_video_display.html

## Windows owner QA: first run synthetic-only

Your local untracked `.env.backup`, scratch scripts, audio manifests and other personal workspace content must remain untouched. Do **not** run `git clean`, `git reset --hard` or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-gesture-g6-1-local-camera-preview

# No MediaPipe/OpenCV installation, webcam or system pointer required:
python -m unittest discover -s tests -p "test_c16_gesture_g6_1_camera_preview.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v
python -m satou.control.gesture_demo_g6 --synthetic-demo
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
```

Targets: **30 G6.1 mocks**, **26 G6 mocks**, nine-frame demo with 2 click previews, **11 G1 mocks**. These are test targets, NOT already-proven Windows results on G6.1.

## Windows owner QA: optional one-time real camera preview

**Only if the synthetic tests pass and you agree to a short real webcam preview** (real video stays in the local preview window):

1. Use an **isolated Python environment** to avoid changing the existing Satou/Ollama/Whisper/Supertonic packages. On Windows, use an installed supported Python version (example 3.11); if unavailable, use another version with compatible MediaPipe wheels and do not overwrite the base environment.
2. Install the optional libraries in the isolated environment (never use `pip install` against the primary runtime for G6.1):
```powershell
py -3.11 -m venv workspace/.venv-gesture
workspace/.venv-gesture/Scripts/python.exe -m pip install "mediapipe>=0.10,<0.11" "opencv-python>=4.8,<5"
```
3. Manually download Google's official model asset, only after reviewing the URL and choosing to do so:
```powershell
New-Item -ItemType Directory -Force workspace/models | Out-Null
Invoke-WebRequest "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task" -OutFile workspace/models/hand_landmarker.task
Get-Item workspace/models/hand_landmarker.task | Select-Object Name,Length
```
   The **script does not download anything itself**, and neither model nor camera frames are committed to Git.
4. Close any concurrent Capri PC Control experiment, ensure no other app is holding the webcam, then run this optional CLI from the **repository root**:
```powershell
workspace/.venv-gesture/Scripts/python.exe -m satou.control.gesture_camera_g6_1 --camera-preview
```
   Read the warning; type `AKTIFKAN KAMERA G6.1` to grant one local session, or any other text to cancel. The UI should display a camera preview, a bright ACTIVE indicator, gesture preview text and small fingertip marker. Move one hand and pinch for at least 240ms; expect a `click_preview` label but **no real Windows click/mouse move**. **Press ESC/Q** to stop; session also stops after 45 seconds or when the preview closes.
5. Share **only the final sanitized CLI status** (such as `stopped: user_stop; frames=...; click_previews=...`), not raw camera imagery, application private content or a picture of your desktop. Note whether OS cursor remained unmoved and webcam light went out afterward.

**Never disable Windows Camera privacy controls to force this to work.** Camera failure returns a sanitized status. There is no reason to retry if a different app has control of the device.

## Next after Windows QA

- If G6.1 tests pass and real preview behaves correctly, checkpoint as **read-only camera observation accepted**.
- Only after explicit new scope approval should G6.2 implement a native mouse input adapter, with **physical emergency stop**, mouse-up cleanup, release on lost tracking, speed/size calibration, per-session expiration, no unintended clicks while idle, and strict PC/Gesture mode exclusivity. That new functionality is **not present** in G6.1.
- Keep Capri Chat/All Chat, F9/F8/F7 mic, bubble, avatar perching, Supertonic, memory and the S16 synthetic-only Groq policy unchanged. No private webcam frames to providers.
