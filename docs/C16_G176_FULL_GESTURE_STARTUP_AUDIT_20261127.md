# C16-G17.6 — Capri Gesture comprehensive startup audit / managed launch parity

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g17-6-managed-startup-audit`  
**Parent:** `feature/c16-g17-5-landmarker-preflight` (preserve G16 Night City/mic/avatar and G17.1–G17.5).  
**State:** CODE AND TESTS COMMITTED; **G17.6 Windows build/smoke and native diagnostic result NOT YET REPORTED**. G17 native gesture **BLOCKED**, no checkpoint.

## G17.6 owner Windows acceptance update — 2026-11-27 (no-camera PASS)

The owner checked out G17.6 and directly verified focused **10/10 Python PASS**, **674/674 curated offline PASS**, **682 desktop smoke checks/0 failures PASS**, and successful .NET build (only old CS0649). The actual Night City Settings screenshot after pressing **DIAGNOSA STARTUP · TANPA KAMERA** while Capri Voice was ready reads:

`OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`

Thus the managed Voice→WinForms→gesture venv process chain, redirected STDIN/STDOUT, cv2/mediapipe imports, local model initialization and cleanup were **verified in that no-camera diagnostic**. All eight audited env *presence bits* were 0, without reading their values. **No real G15 START GESTURE, CAMERA ON or ACTIVE was established in this G17.6 log.** The last real failed START screenshot came from G17.5: `Mengimpor OpenCV (cv2) · 89s` since subprocess launch; not proof cv2 itself ran for precisely 89 seconds. G17 real startup remains BLOCKED and no native checkpoint was accepted.

**Next:** [G17.7 G15 STOP-listener / input-lock differential QA](C16_G177_G15_STOP_THREAD_LOCK_ISOLATION_QA_20261127.md). This specifically tests the G15-only Python daemon STOP thread and cooperative desktop-input lock individually and together using real Capri-managed **no-camera subprocesses**, because G176 did not reproduce those two behaviors. No blind reinstall or removal of F12/consent/input lock.

## 1. Latest actual Windows evidence — factual acceptance

The owner fetched and checked out `feature/c16-g17-5-landmarker-preflight`. They ran:

- `python -m unittest discover -s tests -p "test_c16_g175_landmarker_preflight.py" -v`: **9/9 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **664/664 PASS**, no real camera, mouse, cloud.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **671 checks/0 failures PASS**.
- `& ".\\workspace\\.venv-gesture\\Scripts\\python.exe" -m satou.control.gesture_landmarker_preflight_g175 --offline-landmarker`: **`result=ready; last_stage=landmarker_closed`**, meaning the same fixed `workspace/models/hand_landmarker.task` could initialize and close **outside the full Capri application**, without a camera. This does NOT prove the camera works or that the test was run with Capri voice in parallel.
- `.\\Start-Capri-Full.cmd`: reached `Siap menerima input F9`; subsequent **real Capri Settings screenshot** shows `STARTING · Mengimpor OpenCV (cv2) · 89s · Masih memuat; STOP dapat membatalkan`. The **89s are since subprocess launch**, not measured elapsed OpenCV import time. **No `camera_active`, `input_armed`, F12 native acceptance, scroll or actual pointer successful session was observed.**
- Owner's working tree has many unrelated untracked files and backups. Do not clean, reset, sweep-stage or overwrite these.
- Launcher continues to print `model=gemma3:4b` with Ollama preload ~22s rather than preferred Groq Companion. Treat that provider choice as a distinct task; GPU/CPU resource contention is a *hypothesis*, not an established gesture root cause. The Python `requests` version warning is from the **voice Python**, not evidence that gesture-venv OpenCV is broken.

**G17.5 offline owner PASS; native gesture remains BLOCKED.**

## 2. Comprehensive source-path audit (actual code)

| Stage | Actual observed/source behavior | Verified vs uncertain |
| --- | --- | --- |
| Launcher | `Start-Capri-Full.cmd` builds WinForms then launches global `python main.py --voice --avatar --character capri`. | Observed. |
| Python Voice → WinForms | `satou.desktop_bridge.voice_feed.VisualVoiceFeed.launch()` invokes `dotnet Satou.Desktop.dll` from voice Python, forwarding a copied process environment plus `SATOU_...` UI vars, and redirects stdin/stdout. | Verified in source; no private env values inspected. |
| Settings → child | `CapriGestureProcess.Start` uses **gesture venv** `workspace/.venv-gesture/Scripts/python.exe`, repo working directory, `-u -m satou.control.gesture_runtime_g14 --capri-gesture-g15`, redirected stdin/stdout, hidden window, and the *inherited WinForms environment*. It writes exact G15 typed consent. | Verified in source. GUI successfully reaches fixed `opencv_loading` marker; child process and G15 consent handshake executed. |
| G15 Python | Starts stdin STOP listener, then obtains desktop input lock, checks the local hand model, calls `importlib.import_module("cv2")` then `"mediapipe"`. | Verified in source. Latest screenshot means the last progress token accepted by UI was `importing_opencv`; it does **not** prove DLL import is still executing at that exact instant. |
| OpenCV/MediaPipe probes | G17.3 separate `-I` module imports ready; G17.4 sequential `isolated_pair`, `normal_pair`, `runtime_pair` ready in PowerShell. | Owner-verified **outside** voice/WinForms environment. Does not test redirected I/O, G15 stop thread, input lock or load while voice is active. |
| Hand model | G17.5 `HandLandmarker.create_from_options` with fixed model in standalone venv succeeds and closes. | Owner-verified outside managed app; **not** a real webcam test. |
| Camera & input | Actual G14 runtime only opens `VideoCapture` after native imports/model init, then prearm, then cursor input. F12/pointer takeover/Stop remain scoped to the approved session. | **NOT REACHED/NOT ACCEPTED** on latest owner evidence. |
| Timeout/safety | Existing live G15 STOP is cooperative. During an OS/native import that does not return, it cannot interrupt an import safely. Do **not** kill the real gesture child (may have button ownership on other paths) or disable the input lock. | Known limitation; status should distinguish loading vs camera active. |

**Primary diagnostic gap:** All prior no-camera probes were launched from **PowerShell**, not from **WinForms spawned by the active Voice process**. That means the inherited environment, process chain, Windows stdio redirection and concurrent AI/voice footprint were not reproduced. Source evidence alone cannot prove whether the hang is a per-process native DLL stall, inherited Python env pollution, parent/child I/O, or resource contention; do not claim a root cause without reproducible evidence.

## 3. G17.6 implemented safety-limited audit

### New local Python module

`satou/control/gesture_launch_parity_g176.py` accepts only `--offline-launch-parity` and an unrelated, internally sent `AUDIT STARTUP G176` token via redirected stdin (never G15 consent). Then, **without a camera**, imports the current G14 runtime; checks the same fixed .task model; imports OpenCV followed by MediaPipe; instantiates and closes MediaPipe VIDEO/num_hands=2 HandLandmarker. It writes only closed-set `[C16-G176] phase=...` markers, no arbitrary exceptions, paths, frames or window text. Invalid CLI/handshake denies before imports.

### Matching WinForms child (this is the key difference from G17.5)

New `apps/satou-desktop/CapriGestureStartupDoctor.cs`, wired through `CapriGestureProcess`, `AvatarForm` and `SettingsForm`, uses the **same selected gesture Python executable, working directory, UseShellExecute=false, CreateNoWindow=true, redirected stdin/stdout, no redirected stderr and `-u -m` invocation** from the **actual managed Capri WinForms process**. It receives the same inherited environment that the real gesture subprocess would receive. It does NOT acquire a gesture input lock, request camera permission, process frames or move/click the desktop. The constructor/stage grammar are fixed, and arbitrary stdout is discarded.

Capri Night City Settings → Gesture Control includes **`DIAGNOSA STARTUP · TANPA KAMERA`**. This uses existing compact Night City button/style, independent of Start Gesture. Diagnostic status is visible in the same status line with elapsed seconds; completion prints:

`OFF · DIAG ready | last_stage=landmarker_closed | env_flags=XXXXXXXX | camera=OFF` **only if** the matched WinForms child actually finished.

Otherwise, the operator sees `OFF · DIAG timeout | last_stage=opencv_loading | env_flags=XXXXXXXX | camera=OFF` (or corresponding fixed stage). `env_flags` is an **8-bit presence mask, never values**; the bits in order represent `PYTHONPATH`, `PYTHONHOME`, `VIRTUAL_ENV`, `CONDA_PREFIX`, `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, and `CUDA_VISIBLE_DEVICES`. Example `10001000` only means PYTHONPATH and OMP_NUM_THREADS were defined; it reveals **no paths or setting values**. Presence flags are diagnostic evidence, not a conclusion about causality. A bitmask may read `unknown` if the child could not report it. The **60-second timeout applies ONLY to this no-camera diagnostic child**, which may be killed; do not copy this termination behavior to the actual G15 gesture child. During the diagnostic, START is blocked, and pressing Stop cancels only the diagnostic. An active G15 session prohibits starting a doctor. The owner still has to type the existing G15 consent separately to start a real session.

### Tests

- `tests/test_c16_g176_launch_parity.py`: **10** synthetic checks, covering strict invocation, nonconsent token, denied missing/wrong handshake, ordered model/import/tracker close, invalid model, OpenCV/MediaPipe import failure, exception sanitization and environment-value redaction.
- Curated offline gesture bundle target grows **664 → 674**; this is a **target, not yet an owner result**.
- Desktop smoke adds **11** pure contract checks for the no-camera child, fixed stage whitelist, timeout, command arguments, consent separation, redirected process options and 8-bit environment flags. Desktop smoke target grows **671 → 682**, and .NET Windows build/test remain **PENDING** until owner supplies evidence.

## 4. Windows operator acceptance — minimal safe sequence

Close any lingering real gesture session (OFF) and close the old Capri process. Preserve unrelated untracked backups/files.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-6-managed-startup-audit
# Or, when locally present: git switch feature/c16-g17-6-managed-startup-audit

python -m unittest discover -s tests -p "test_c16_g176_launch_parity.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Expected, **unverified**: 10 focused tests, 674/674 curated, 682 desktop smoke checks, .NET build succeeds (old CS0649 may persist). Stop here and return a failure log if any test fails; **do not** start physical camera to bypass testing.

Once offline tests pass, start only managed Capri Voice:

```powershell
.\Start-Capri-Full.cmd
```

Wait for `Siap menerima input F9`. Open Settings → CAPRI AVATAR → Gesture Control; **do not type G15 consent or press START GESTURE**. Press **`DIAGNOSA STARTUP · TANPA KAMERA` exactly once** and observe status for up to 60 seconds. Record only the final `OFF · DIAG <result> | last_stage=<fixed_phase>` (or a Settings screenshot with private UI hidden). This tests **the actual WinForms-launched child while Voice remains loaded**, unlike the PowerShell probes.

If the doctor returns `timeout`, `probe_failed` or `transport_failed`: **do not start real Gesture**. Compare against the known PowerShell G17.5 `ready`: focus next fix on inherited env/stdio/resource state and the failed exact phase, without reinstalling packages or blindly changing GPU/CPU settings.

If the doctor returns `ready; last_stage=landmarker_closed`: only then, **in a separately human-consented G15 session**, try Start Gesture once while testing no application with valuable data and left/right holds OFF. If live G15 still stalls at `opencv_loading`, focus next investigation on differences **still not mirrored**: G15 stdin listener thread, desktop input lock, stage/Stop timing. No blanket `pip install`, no random auto camera restart.

The dock/UI must preserve Voice F9, Chat/All Chat, theme, G15 permission, F12, center-once, pointer takeover and scroll cursor-fixed safety. There is no new `Mulai Gesture` consent, camera preview ON/OFF/size/position or gesture mapping implementation in G17.6; those remain G19–G20+ roadmap.

## 5. Handoff / checkpoint

Status: **G17.5 OFFLINE OWNER PASS, G17.6 CODE IMPLEMENTED / WINDOWS PENDING, G17 NATIVE BLOCKED**. No accepted G17 native checkpoint. Update `docs/C16_GESTURE_PROGRESS_TRACKER.md`, `docs/PROJECT_STATUS.md` and this QA after the owner supplies *actual* G17.6 results, with fixed phase/elapsed and validation counts. Prefer a smallest possible verified fix based on the exact managed-path outcome, not more unrelated standalone probes.
