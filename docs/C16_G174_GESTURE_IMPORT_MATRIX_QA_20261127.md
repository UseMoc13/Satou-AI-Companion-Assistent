# C16-G17.4 — Capri gesture still cannot start: combined imports / environment matrix

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g17-4-startup-import-matrix`  
**Base:** `feature/c16-g17-3-import-hang-diagnostics`  
**Status:** code and tests committed to GitHub; **new G17.4 Windows tests and native acceptance PENDING.**

## New real Windows owner findings (G17.3) — accepted offline only

The owner checked out `feature/c16-g17-3-import-hang-diagnostics` with all unrelated untracked backups/files preserved. Observed **8/8 targeted G17.2 tests PASS**, **10/10 targeted G17.3 tests PASS**, curated **646/646 PASS** (`camera=OFF`, `cursor_moves=0`, `cloud=OFF`), WinForms desktop smoke **671 checks/0 failures PASS**, and `.NET build` succeeded with only the existing CS0649 warning. The gesture venv is **Python 3.12.4**.

The G17.3 `--offline-import-check` running under `workspace/.venv-gesture/Scripts/python.exe` produced `cv2=ready`, `mediapipe=ready`, `result=ready` with the camera OFF. The owner then launched `.\\Start-Capri-Full.cmd`; voice reached `Siap menerima input F9`, and stated **"Masih tidak bisa start"** for gesture. The attached terminal log **does not contain** a G17.3 Night City gesture status screenshot or `stop_at=...`, so we **cannot** assert which module or phase blocked in this newest attempt. The preceding G17.2 attempt had shown `Memuat OpenCV / MediaPipe · 189s`. The launcher still outputs `model=gemma3:4b` (separate provider-routing task); not proof of gesture root cause.

**G17.3 is OFFLINE OWNER PASS, native gesture BLOCKED. No G17 native checkpoint.**

## Why previous probe was insufficient

G17.3 imports **each dependency in a distinct subprocess with Python `-I`**, before the full Capri voice workload is launched. The actual gesture child imports both sequentially in **one regular Python process**, after the Satou runtime imports, and while voice/AI may already be resident. A `ready` isolated result therefore cannot prove the combined startup path works. Do not reinstall packages, change safety guards, or lower cursor/scroll thresholds based on this result.

## G17.4 code delivered (OFFLINE ONLY)

New `satou/control/gesture_startup_matrix_g174.py` is a fixed-command, local test runner that invokes **the same `sys.executable` that the user selected** (must be the gesture venv) in three **child processes**. Each profile is capped at **45 seconds**; hanging diagnostic child is terminated by `subprocess.run` timeout. None of these children has any permission to call `VideoCapture`, track hands, start a mic, inject Windows input, invoke an AI tool or send cloud requests. Camera remains OFF. They import only Python modules; unintended import-time package cache side effects are not relied upon.

| Profile | What it tests | Interpretation |
| --- | --- | --- |
| `isolated_pair` | `python -I -u -c` imports `cv2` **then** `mediapipe` in the **same process** | Identifies interaction even with Python env/user paths ignored |
| `normal_pair` | Ordinary `python -u -c` imports `cv2`, then `mediapipe` in one process | Tests impact of `-I` and inherited Python environment |
| `runtime_pair` | Ordinary `python -u -c` imports `satou.control.gesture_runtime_g14` first, then `cv2` and `mediapipe` | Closest **no-camera** mirror of approved gesture child import sequence |

Each subprocess prints only fixed stage tokens: `runtime_loading/runtime_ready`, `opencv_loading/opencv_ready`, `mediapipe_loading/mediapipe_ready`. Python import stdout/stderr is suppressed; UI/terminal receives only `ready`, `timeout`, `import_failed`, `launch_failed`, and `last_stage` fixed enum. No raw paths, traceback, personal window information, local credentials, frames or microphone data.

New `tests/test_c16_g174_startup_import_matrix.py` adds **9 mocked tests**: exact CLI/mode allowlist, three profiles, non-shell execution, suppressed private output, timeout, malformed stage, incomplete import, nonzero exit and launch errors. Curated bundle target becomes **655**, desktop smoke remains **671** (no production WinForms changes in G17.4).

**G17.4 is diagnosis, not a proven startup performance repair.** Do not call G17 native accepted without user device evidence.

## Windows: test 1 — fully offline

From root of repo (avoid destructive Git operations):

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-4-startup-import-matrix
# If already present: git switch feature/c16-g17-4-startup-import-matrix

python -m unittest discover -s tests -p "test_c16_g174_startup_import_matrix.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

Targets not yet verified: **9/9**, **655/655**, **671 smoke**. Previous G17.3 **646/646 and 671** were actually observed by owner; don't mark G17.4 PASS until rerun.

## Windows: test 2 — reproducing imports in actual gesture Python

**Keep Capri/gesture camera OFF** for the first run:

```powershell
$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_startup_matrix_g174 --offline-matrix
```

The command runs three child import experiments, each with 45s timeout. On normal environment, expected results are e.g.:

```text
[C16-G174] mode=isolated_pair; result=ready; last_stage=mediapipe_ready; camera=OFF; input=OFF
[C16-G174] mode=normal_pair; result=ready; last_stage=mediapipe_ready; camera=OFF; input=OFF
[C16-G174] mode=runtime_pair; result=ready; last_stage=mediapipe_ready; camera=OFF; input=OFF
[C16-G174] combined_imports=ready; camera=OFF; input=OFF; cloud=OFF
```

**If any result is timeout or import_failed: do not start a real gesture session.** Preserve results and investigate the exact profile and last stage. If `isolated_pair=ready` but `normal_pair=timeout`, inherited Python environmental variables/path differences are candidates. If both pairs ready but `runtime_pair=timeout`, examine interactions with Satou's own imports.

**If all three return ready:** optionally run `.\\Start-Capri-Full.cmd`, wait until Capri voice says `Siap menerima input F9`, and, **without starting Gesture or opening any camera**, rerun the same matrix in a second PowerShell terminal. If this second run times out, investigate resource contention or parent-vs-child environment. If both runs succeed but actual gesture remains blocked, inspect the exact G17.3 `STARTING` stage and `OFF · ... stop_at=` in Capri (or capture a screenshot of Settings with sensitive data hidden) rather than assuming imports are the cause. Do not launch another gesture while the old gesture child is still STOPPING.

No changes to user's venv, Python packages, Groq credentials, user files, gesture settings or Git checkpoints are made by this diagnostic code.

## Resume / gate

- **Native gesture startup remains BLOCKED** until `CAMERA ON`, `ACTIVE` and safe Stop are actually observed on the owner machine.
- After receiving matrix outputs, choose the smallest next fix: isolated-env launch **only if justified by environment evidence**, dependency import audit **only for a failing package/profile**, or WinForms child/camera driver lifecycle audit **if all imports pass**.
- Preserve G16 Night City, F9 voice/mic, Capri chat, G15 exact typed consent, F12, no camera on app launch, mouse safety, G17.1 behavior and future G19/G20 custom Night City preview/typed `Mulai Gesture` roadmap.
- Update `docs/C16_GESTURE_PROGRESS_TRACKER.md`, `docs/PROJECT_STATUS.md`, README and this QA after each owner result. Never invent PASS.
