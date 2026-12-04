# C16 Gesture G6.1 — Opt-in LOCAL webcam landmark preview

**Date:** 2026-11-26
**Branch:** `feature/c16-gesture-g6-1-local-camera-preview`
**Accepted parent:** `checkpoint/c16-gesture-g6-offline-qa-20261126`
**Status:** **G6.1 live local webcam preview accepted by owner**: camera mocks 29 pass/1 symlink skip, G6 26/26, environment helper 17 pass/1 symlink skip; real MediaPipe session processed 400 frames and one click preview, no physical Windows click. The initial leading-space consent was rejected. Camera preview accepted only; physical mouse control not implemented.

## C16-G6.1 owner Windows LIVE CAMERA acceptance (2026-11-26)

**Tests:** camera mock 30 run: 29 passed/1 skipped (Windows symlinks); G6 core 26/26; environment helper 18 run: 17 passed/1 skipped (Windows symlinks). Isolated Python 3.12.4 MediaPipe 1.2.3 and model preflight: dependencies_ready=true; model_present=true.

**Owner live trial:** First typed approval contained a leading space, correctly rejected before opening the webcam. Exact second approval opened the webcam; MediaPipe initialized XNNPACK CPU inference. Final output: stopped: session_limit; frames=400; click_previews=1. The 400-frame cap was reached, not a camera/inference failure. Physical clicks=0, mouse=OFF, cloud=OFF. Nonfatal LiteRT/XNNPACK warnings appeared. ESC and visible indicator were not individually confirmed by the owner. This proves a **live local camera/gesture preview**, not OS pointer/click control nor global cross-process PC/Gesture arbitration.

**Packaging caution:** Pip installed both opencv-python 4.14.0.94 and opencv-contrib-python 5.1.0.95 into the **isolated** gesture venv. OpenCV advises against multiple packages providing the cv2 namespace. MediaPipe depends on the contrib variant; future instructions should install only mediapipe==1.2.3 and let it install opencv-contrib-python. The working environment does not require an immediate destructive change. If optional cleaning is desired, first inspect the isolated environment, uninstall both OpenCV variants **only there**, reinstall opencv-contrib-python, run pip check and the offline --verify helper. Do not touch the primary Satou Python. Source: https://github.com/opencv/opencv-python

**Accepted recovery:** checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. Earlier G6.1 mock and G6 offline checkpoints are preserved. All Capri Chat, voice, avatar, tools and S16 cloud privacy unchanged. Next G6.2 should start with pure screen-space pointer preview before any OS mouse action.

---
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

## Owner Windows G6.1 mock QA and environment blocker — 2026-11-26

Owner ran `test_c16_gesture_g6_1_camera_preview.py`: **29 passed, one skipped due to unavailable Windows symlink privileges**, zero failures. G6 26/26 passed; synthetic 9 frames/2 preview clicks/0 physical input. Owner then attempted `py -3.11 -m venv workspace/.venv-gesture`, which returned **No suitable Python runtime found**. Later commands pointing at `workspace/.venv-gesture/Scripts/python.exe` failed because the virtual environment had **not** been created. The fixed official Google model URL downloaded without a visible error, but the model's size and integrity have not been independently verified. No camera preview was run.

This is an **environment prerequisite failure**, not a MediaPipe tracking failure. There is **no need to install Python 3.11 specifically**. Google's current Python setup guide lists Python **3.9–3.14**; PyPI MediaPipe **1.2.3** (released 2026-11-11) provides `py3-none-win_amd64` and `win_arm64` wheels. The previous instruction pinning `mediapipe>=0.10,<0.11` should **not** be reused by default for a newly created 2026 environment. Official sources: https://developers.google.com/edge/mediapipe/solutions/setup_python and https://pypi.org/project/mediapipe/1.2.3/ .

Recovery: `checkpoint/c16-gesture-g6-1-mock-qa-20261126` references the exact original code tested on Windows before the helper fix. The new helper code/tests on this branch remain owner QA pending; the camera is still not validated.

## Windows owner QA: interpreter-neutral isolated setup

The new `scripts/gesture_env_g6_1.py` helper is **OFFLINE and non-mutating by default**: `--probe` reports only version/bitness and boolean presence, `--verify` imports package APIs in the isolated interpreter without starting camera, and explicit `--create-venv` **only creates the isolated virtual environment**; it never installs pip packages, downloads a model or opens a webcam. It refuses unsupported/32-bit Python and refuses to overwrite a partially created environment.

### 1. Test newly committed code first (no camera/network/install)

```powershell
git status --short --branch
git pull --ff-only origin feature/c16-gesture-g6-1-local-camera-preview

# New: 18 offline tests (the symlink test may skip on Windows):
python -m unittest discover -s tests -p "test_c16_gesture_g6_1_env.py" -v

# Carry-forward: G6.1 30 tests, G6 26 tests
python -m unittest discover -s tests -p "test_c16_gesture_g6_1_camera_preview.py" -v
python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v

# See which interpreters are installed; none of these opens camera:
python --version
py -0p
python scripts/gesture_env_g6_1.py --probe
```

### 2. Create a venv with a Python version you ALREADY have

If `--probe` shows `python_compatible=true`, the currently invoked `python` can be used. Create **only** the isolated venv:

```powershell
python scripts/gesture_env_g6_1.py --create-venv
```

If `python_compatible=false`, use `py -0p` to select an **installed** 64-bit Python 3.9–3.14, for example:

```powershell
# Example ONLY if Python 3.12 is actually listed by py -0p:
py -3.12 scripts/gesture_env_g6_1.py --create-venv
```

If no compatible Python is installed, **stop here** and report the two version-list outputs. Do not overwrite the Python environment powering Satou, Whisper, Ollama or Supertonic. If the helper reports a **partial venv**, do not delete it automatically; inspect local contents first.

### 3. Install dependencies only if YOU choose to proceed

This is an explicit pip operation inside the new isolated venv; unlike the helper, it **uses the package network**. Run these commands only after `isolated_venv_created` or `venv already exists` appears:

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m pip install --upgrade pip
& $gesturePython -m pip install "mediapipe==1.2.3" "opencv-python>=4.8,<5"
```

If pip reports an incompatibility, keep the error and report it; **do not** force-install packages or replace the current Satou Python environment. 1.2.3 is a specific current stable release used to reduce moving-target behavior, not a guarantee of support for every interpreter/platform combination.

### 4. Verify packages and model without webcam

The official model was already downloaded in the user's log, so **do not re-download by default**. Check the fixed ignored file and locally verify imported APIs:

```powershell
Get-Item ".\\workspace\\models\\hand_landmarker.task" | Select-Object Name,Length
python scripts/gesture_env_g6_1.py --verify
```

Expected: `dependencies_ready=true; model_present=true`. This validates basic import compatibility and model existence/size, **not** the model contents or actual tracking.

### 5. Optional local one-time camera preview — only after verification

Close any competing PC Control experiment and camera application. The CLI explicitly asks for `AKTIFKAN KAMERA G6.1` and never sends data to cloud:

```powershell
& $gesturePython -m satou.control.gesture_camera_g6_1 --camera-preview
```

The preview must display a visible CAMERA ACTIVE indicator, stop with ESC/Q/window X, or terminate after 45 seconds. Move one hand and pinch; this produces an on-screen **click_preview** but never a Windows mouse click. Share only the final sanitized `stopped: ...; frames=...; click_previews=...` status, not real webcam frames or private background imagery. If the webcam privacy controls block access, honor that block instead of weakening them.

**Important:** Even a valid G6.1 preview uses a process-local gesture controller only; it cannot arbitrate unrelated, already-running PC-control processes. Full lifecycle arbitration is a future G7 integration gate.

## Next after Windows QA

- If G6.1 tests pass and real preview behaves correctly, checkpoint as **read-only camera observation accepted**.
- Only after explicit new scope approval should G6.2 implement a native mouse input adapter, with **physical emergency stop**, mouse-up cleanup, release on lost tracking, speed/size calibration, per-session expiration, no unintended clicks while idle, and strict PC/Gesture mode exclusivity. That new functionality is **not present** in G6.1.
- Keep Capri Chat/All Chat, F9/F8/F7 mic, bubble, avatar perching, Supertonic, memory and the S16 synthetic-only Groq policy unchanged. No private webcam frames to providers.
