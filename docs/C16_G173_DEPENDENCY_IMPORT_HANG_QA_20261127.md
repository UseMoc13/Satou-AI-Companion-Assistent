# C16-G17.3 — Gesture import-hang isolation + QA handoff

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g17-3-import-hang-diagnostics`  
**Parent:** `feature/c16-g17-2-startup-stop-lifecycle`  
**Status:** IMPLEMENTED IN GITHUB, **owner Windows G17.3 offline and native checks PENDING**. No accepted native gesture release/checkpoint. 

## Actual G17.3 owner Windows update (2026-11-27) — offline PASS, native BLOCKED

The owner ran exactly the G17.3 test gate after switching branches: **G17.2 8/8 PASS**, **G17.3 10/10 PASS**, curated **646/646 PASS**, desktop smoke **671 checks/0 failures PASS**, .NET build PASS (old `CS0649`). The actual gesture Python is **3.12.4**, isolated dependency probe `cv2=ready` and `mediapipe=ready`. Capri Full voice reached F9 ready. However the owner reports **"Masih tidak bisa start"** for the gesture. The uploaded G17.3 log contains **no new Settings startup phase, Stop reason or native gesture actions**; do not infer the specific new stalled module. The earlier 189-second combined import stall belongs to G17.2 only. **G17.3 code is OFFLINE ACCEPTED by owner, native BLOCKED**.

Next branch: `feature/c16-g17-4-startup-import-matrix` adds a strictly offline, timeout-bounded **single-process combined import comparison** under isolated vs normal Python and Satou runtime preload, to test what the earlier separate `-I` probes could not. [G17.4 QA](C16_G174_GESTURE_IMPORT_MATRIX_QA_20261127.md), [Progress Tracker](C16_GESTURE_PROGRESS_TRACKER.md). Avoid new live camera starts until this matrix is evaluated.

## Actual owner Windows evidence and why G17.2 is blocked

- Source branch checked out successfully: `feature/c16-g17-2-startup-stop-lifecycle`; existing untracked backups/files were preserved.
- Targeted `test_c16_g172_startup_stop_lifecycle.py`: **14 tests ran, all passed**, but **only 8 belong to G17.2**. The extra six are G14 mock fixture tests accidentally exposed to unittest discovery because the source imported `G14MockRuntimeTests` (a subclass of `unittest.TestCase`) directly into the G17.2 test module's top-level namespace.
- Curated bundle `gesture_qa_bundle_g9 --offline`: **FAIL** at the G17.2 suite: `observed=14; expected=8; failures=0; errors=0; methods=count_mismatch`. All previous suites through G17.1 passed, but the bundle did **not** reach its final target. Never label G17.2 `636/636 PASS`.
- Desktop smoke **667 checks / 0 failures — PASS**.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **PASS**, old `SettingsForm.receiveFacts` **CS0649** warning, no new errors reported.
- Full Capri voice launcher reached `Siap menerima input F9`. One native gesture session after typed permission stayed at **`STARTING · Memuat OpenCV / MediaPipe · 189s · Masih memuat; STOP dapat membatalkan`**. No `camera_active`, `prearm`, `ACTIVE` proof, camera movement or scroll accepted. Screenshot supplied by owner. **Root cause beyond module-import stage remains unknown**.
- Python voice launcher printed `model=gemma3:4b`, not the intended Groq Companion route; this is a separate backlog issue, **not evidence for the import stall**.

## G17.3 committed fixes

1. **Fix false test count:** `tests/test_c16_g172_startup_stop_lifecycle.py` now imports `test_c16_g14_three_gesture_desktop` as a **module alias** and constructs the fake `G14MockRuntimeTests` via that alias; unittest discovery should now collect **8 G17.2 tests**, not 14.
2. **Disambiguate import startup:** `satou/control/gesture_runtime_g14.py` retains all G15 consent, F12, STOP, input lease, local-only processing and startup phases, while emitting additional fixed line-delimited tokens: `importing_opencv`, `opencv_ready`, `importing_mediapipe`, `mediapipe_ready` (only for Capri-approved G15 sessions). Cancellation checks occur after each completed import, preventing camera activation after a previously received Stop; Python cannot safely interrupt an OS/native import that is already in progress. If STOP is pressed during `STARTING`, Capri shows `STOPPING · Stop dikirim; menunggu import native selesai jika masih berjalan`, rather than implying that the camera was already active.
3. **Night City feedback:** `CapriGestureStartupPolicy.cs` displays `Mengimpor OpenCV (cv2)` vs `Mengimpor MediaPipe` as distinct `STARTING` states with existing elapsed seconds. Strict marker allowlist; no arbitrary Python output forwarded into GUI.
4. **Standalone offline dependency probe:** new `satou.control.gesture_dependency_probe_g173 --offline-import-check` uses **the current gesture Python interpreter** and launches **one isolated subprocess per allowlisted import**, with a hard **30-second timeout per module** and no camera, OS injection, mic, arbitrary text, subprocess shell, cloud, or file output. It discards stdout/stderr, reports only `cv2=ready|timeout|import_failed|launch_failed` and corresponding MediaPipe status. Running this while another real gesture session is active is unnecessary; close that session first. `-I` may expose an environment/configuration difference from the normal runtime; treat a successful probe as diagnostic evidence, not hardware acceptance.
5. **Test scope:** new `tests/test_c16_g173_dependency_import_diagnostics.py` **10 fake-only tests**, existing G17.2 **8** after discovery isolation, curated offline target **646**, desktop smoke has **4 additional** stage checks, target **671**. **These numbers are targets, not observed G17.3 PASS**.

## Step 1 — Git branch and offline QA (no device access)

Use PowerShell from repo root. Do not `git clean`, `git reset --hard`, `git add .`, force-push or erase local `.env.backup`, audio manifest, experimental scripts, datasets, model or venv files.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-3-import-hang-diagnostics
# If local branch already exists: git switch feature/c16-g17-3-import-hang-diagnostics

python -m unittest discover -s tests -p "test_c16_g172_startup_stop_lifecycle.py" -v
python -m unittest discover -s tests -p "test_c16_g173_dependency_import_diagnostics.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Expected, NOT YET VERIFIED: **8/8 G17.2**, **10/10 G17.3**, **646/646 offline**, **671 desktop smoke**, .NET build success (old CS0649 warning may persist). If any fails, no real camera/start gesture should be tried.

## Step 2 — Offline import isolation using the gesture venv

After closing any previous gesture session (camera OFF), run the separately installed gesture Python rather than the global Python used for voice, from project root:

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython --version
& $gesturePython -m satou.control.gesture_dependency_probe_g173 --offline-import-check
```

Expected output **only if installed modules load normally**:

```text
[C16-G173] importing=cv2; camera=OFF; input=OFF
[C16-G173] cv2=ready; camera=OFF; input=OFF
[C16-G173] importing=mediapipe; camera=OFF; input=OFF
[C16-G173] mediapipe=ready; camera=OFF; input=OFF
[C16-G173] result=ready; no_device_access=TRUE; no_cloud=TRUE
```

If `cv2=timeout`, investigate OpenCV/DLL/venv compatibility in isolation. If `mediapipe=timeout`, investigate MediaPipe/native dependency; if `import_failed` check installed versions and package integrity **after** collecting evidence. `ready` for both in isolated processes does not prove the combined runtime will load normally, and does not prove actual camera access. No uncontrolled `pip install -U` or `pip uninstall` without a separate compatibility review.

## Step 3 — Controlled Capri launch (only if steps 1 and 2 pass)

```powershell
.\Start-Capri-Full.cmd
```

1. Open **Capri Settings → CAPRI AVATAR → Gesture Control**, keep Left Hold OFF, Right Hold OFF and Scroll ON. The existing G15 typed manual approval remains `IZINKAN KONTROL GESTUR DESKTOP G15` (new `Mulai Gesture` planned for G20).
2. Click **START GESTURE** exactly once. Watch the precise phase: `STARTING · Mengimpor OpenCV (cv2)` → `OpenCV siap` → `Mengimpor MediaPipe` → `MediaPipe siap` → `Menyiapkan detektor tangan` → `Meminta akses kamera` → `CAMERA ON` → `ACTIVE` when prearm completes. Some phases may complete faster than display refresh.
3. If it remains blocked (e.g., `Mengimpor MediaPipe · 30s+`), record stage + elapsed. Click **STOP/RELEASE**; if a native import is not interruptible, process exit may still wait for it to return. Avoid restarting another gesture process while old one is winding down. Do not force-kill a process with potentially held synthetic input; use F12 when an active gesture loop exists.
4. If it becomes ACTIVE, test open palm freeze, index cursor movement, fist scroll with cursor fixed and F12/Stop. Record numeric `M!/R!/A/T/S!` and stop reason; do not share camera images, raw audio, personal screen contents or private coordinates.
5. Update progress tracker with actual owner evidence before accepting native G17. No G18 mapping/keyboard/Mic hold work until G17 startup and input safety acceptance.

## Next fault-isolation decisions

- Probe times out specifically on `cv2` or `mediapipe` → review Python venv installation, module versions and applicable native DLLs with sanitized version data; do not blindly reinstall packages.
- Probe says both ready but Capri still stuck on one import → isolate sequential import in the same process / OS resource contention with voice; capture reproducible stage and environment before optimizing.
- Imports finish but stage stuck at `initializing_landmarker` or `opening_camera` → follow G17.2 model/device investigation; do not tune pointer thresholds.
- The G17.3 branch is **diagnostic and test-discovery fix**, not a proven native performance cure.
