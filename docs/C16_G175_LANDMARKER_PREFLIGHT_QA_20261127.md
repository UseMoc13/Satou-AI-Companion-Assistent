# C16-G17.5 — Model HandLandmarker startup preflight (NO CAMERA)

**Date:** 2026-11-27, Asia/Jakarta  
**Branch:** `feature/c16-g17-5-landmarker-preflight`  
**Parent:** `feature/c16-g17-4-startup-import-matrix`  
**Status:** IMPLEMENTED source and tests in GitHub. **G17.5 Windows verification and native gesture acceptance NOT YET REPORTED**.

## Owner actual G17.5 Windows acceptance update — 2026-11-27

**Offline/desktop G17.5 verified:** focused **9/9 PASS**, curated offline **664/664 PASS**, desktop smoke **671 checks / 0 failures PASS**, .NET launcher build succeeded (old CS0649 warning). The actual gesture venv ran `gesture_landmarker_preflight_g175 --offline-landmarker` and returned **`result=ready; last_stage=landmarker_closed`**. This proves the model was instantiated and shut down **in standalone diagnostic context only**.

**Real Capri is NOT accepted:** after running `.\\Start-Capri-Full.cmd`, user screenshot shows `STARTING · Mengimpor OpenCV (cv2) · 89s`; no CAMERA ON/ACTIVE/cursor or scroll. The 89s is time since process launch, not a per-import duration measurement. The remaining unknown is the **actual managed Voice → WinForms → gesture child environment/stdio/concurrency**, not necessarily missing packages.

**Successor:** `feature/c16-g17-6-managed-startup-audit` adds a no-camera child started by the actual WinForms Capri process via a Night City Settings **DIAGNOSA STARTUP · TANPA KAMERA** button, with 60-second timeout and fixed-stage results, to test this missing launch context. See [G17.6 full audit](C16_G176_FULL_GESTURE_STARTUP_AUDIT_20261127.md) and [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md). **No native G17 checkpoint.**

## Evidence from the actual owner Windows G17.4 run

- Successfully checked out `feature/c16-g17-4-startup-import-matrix`; unrelated untracked secrets, backups, projects, logs etc. remained intact.
- Targeted tests `test_c16_g174_startup_import_matrix.py`: **9/9 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **655/655 PASS**, reported camera OFF, cursor moves 0, cloud OFF.
- In `workspace/.venv-gesture/Scripts/python.exe` G17.4 `--offline-matrix`: `isolated_pair=ready`, `normal_pair=ready`, `runtime_pair=ready`, each with `last_stage=mediapipe_ready`. This demonstrates both packages can import sequentially into a single Python process even after Satou runtime is imported; unlike G17.3's one-per-process probe.
- There is **no G17.4 real Capri Gesture START / Camera ON / ACTIVE evidence** in this new log. The earlier G17.2 native status `Memuat OpenCV / MediaPipe · 189s` is historical. Do not claim the current blocker was proven to be an import failure, nor that it is fixed.
- Latest available desktop smoke **671/671 PASS** and .NET build PASS (legacy CS0649) were from **G17.3 owner testing**; G17.4 did not modify desktop production code. Do not invent fresh G17.4 smoke results.

## Why G17.5 instead of another dependency reinstall

G17.4 tests import **Python packages only**. Capri later calls MediaPipe's native `mp.tasks.vision.HandLandmarker.create_from_options` with the fixed `workspace/models/hand_landmarker.task` model, VIDEO running mode and 2 hands, **before** opening `cv2.VideoCapture`. Model file invalidity, Tasks initialization, native CPU resource contention, DLL loading during the task graph, and camera-driver acquisition still remain plausible but UNCONFIRMED failure points. The user has already seen repeated startup failures; avoid further blind retries and global pip/environment changes.

## New G17.5 diagnostic (safe, bounded, uses the actual model)

Module: `satou/control/gesture_landmarker_preflight_g175.py`, invoked only with `--offline-landmarker` using the **gesture venv**.

One fixed, noninteractive, 60-second-timeout subprocess performs:
1. Import `satou.control.gesture_runtime_g14` from the project root; verify the fixed model `workspace/models/hand_landmarker.task` exists, is not a symlink, extension `.task`, and is 100k–50MB (same basic file constraints as gesture runtime).
2. Import `cv2` and `mediapipe` into that **same subprocess**. This extends G17.4's verified import sequence.
3. Build the **same** `HandLandmarkerOptions` with `model_asset_path`, `RunningMode.VIDEO`, `num_hands=2`; call `HandLandmarker.create_from_options`; close the tracker via a context manager.
4. **Never open `cv2.VideoCapture`, read video frames, acquire a desktop input lease, move or click a mouse, listen to mic, ask for gesture consent, call cloud/LLMs or install packages.** Fixed enum stage markers only; all child stderr/private output discarded; no logs/files are intentionally written.
5. This **diagnostic child** may be terminated on timeout because it never owns a camera or synthetic Windows input. Do NOT apply kill-on-timeout behavior to the real gesture child, which must release held input cooperatively.

Output includes a fixed `result` (`ready`, `timeout`, `model_invalid`, `load_failed`, `launch_failed`) and fixed `last_stage` (`model_valid`, `opencv_ready`, `mediapipe_ready`, `landmarker_initializing`, `landmarker_ready`, `landmarker_closed`, etc.) with no paths/camera data/exception text.

New tests `tests/test_c16_g175_landmarker_preflight.py`: **9 fake-only** tests for strict CLI, no camera/input code, fixed interpreter args, timeout, redaction, absent model, failed import, incomplete native tracker and spawn failure. Curated offline target = **664** (previous G17.4 owner-observed 655 + 9); no WinForms source changes, smoke target remains **671**.

## Safe Windows verification

Close any unfinished gesture session or Capri application before starting G17.5. Preserve untracked files; NEVER use `git reset --hard`, `git clean`, sweeping add or force-push.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-5-landmarker-preflight
# If already tracked: git switch feature/c16-g17-5-landmarker-preflight

python -m unittest discover -s tests -p "test_c16_g175_landmarker_preflight.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets, not observed G17.5 PASS:** targeted 9, curated 664, desktop smoke 671.

Then use **this interpreter**, not the global voice Python, from root of repository:

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_landmarker_preflight_g175 --offline-landmarker
```

This does not open a webcam, and finishes or returns timeout within 60 seconds. If `model_invalid`, inspect only the fixed model file integrity; if `timeout` at `landmarker_initializing` or `load_failed` at model init, audit MediaPipe Tasks graph/local resources rather than the already proven imports. **Do not Start Gesture if preflight fails**.

If offline preflight is `ready`, the next controlled comparison is to **launch Capri Voice only**, wait for managed voice ready, then in **a second PowerShell window** run the same preflight once more **WITHOUT clicking Start Gesture**. A change from `ready` to `timeout` when voice is active would implicate shared process/resource contention; it would not prove a specific culprit. If both preflights are ready, record the exact next Capri Settings `STARTING` stage (or `OFF · ... stop_at=`) on one manually consented native attempt before considering camera-driver investigation. Native G17 acceptance remains pending.

## Safety / continuation

- Capri Chat, All Chat, Mic F9, Groq-vs-legacy model provider separation, custom Night City theme, G15 one-session typed consent, F12, mouse release rules and cursor/scroll gates are unchanged.
- Future G18 poses and G19/G20 preview/placement/theme and shorter `Mulai Gesture` consent are still **roadmap only**.
- After the owner sends G17.5 results, update `docs/C16_GESTURE_PROGRESS_TRACKER.md` and `docs/PROJECT_STATUS.md` with exact measured test counts and `result/last_stage`, not assumptions. If a safe gate fails, fix G17.5 in the same branch; only create an accepted checkpoint after a real camera/input/Stop acceptance run.
