# C16-G17.8 — Fix real G15 gesture startup: preload native libraries before STOP thread and input lock

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g17-8-prelock-native-import`  
**Parent:** `feature/c16-g17-7-g15-lock-thread-isolation`  
**Status:** IMPLEMENTATION / TESTS COMMITTED; **new G17.8 Windows native QA PENDING**, G17 native Gesture has **NOT** yet been accepted.

## Owner G17.8 real Windows update + G17.8.1 test-only correction (2026-11-27)

**G17.8 startup owner feedback: "saya test sudah bisa berjalan gesturnya".** This is the first positive confirmation of native Gesture START after preloading cv2+MediaPipe before STOP listener/input lock. Preserve this runtime path as a working owner-reported baseline. The accompanying screenshot still shows the **old G17.7 no-camera G15 diagnostic timeout** and the terminal output stops after voice ready, so no raw CAMERA ON/ACTIVE/cursor/scroll/Stop steps are independently logged. **Mark STARTUP OWNER-REPORTED WORKING; full G17 safety/input acceptance pending**, not complete.

The G17.8 focused unittest had **6 pass, 4 ERROR**; the curated offline suite **failed** on the same four errors, while desktop smoke **691/0 PASS** and .NET build PASS (legacy CS0649). These errors came from **test setup patching shared `importlib.import_module`**; this caused `unittest.mock.patch` itself to fail resolving later dotted targets. They are **not evidence native OpenCV startup failed**.

Successor `feature/c16-g17-8-1-qa-stability-checkpoint` repairs the four fixture mocks by injecting a fake importer into the real `_capri_preload_dependencies` helper. **Production gesture runtime, Night City Settings, typed manual consent, STOP/F12, camera and input locks are unchanged**. G17.8.1 Windows reruns **10/10 focused** and **692/692 curated** remain **PENDING**, not claimed PASS. The owner already observed **691/0 smoke** and .NET build on original G17.8. [Full new QA/handoff](C16_G1781_OWNER_STARTUP_ACCEPTANCE_QA_20261127.md) and [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

## Owner Windows evidence: why a real runtime fix is justified

Actual owner Windows:
- G17.7 Python focused **8/8 PASS**.
- Curated offline gesture **682/682 PASS**, camera OFF/cursor_moves=0/cloud OFF.
- Desktop smoke **686 checks/0 failures PASS**, .NET build PASS with existing **CS0649 SettingsForm.receiveFacts** warning.
- **G17.6 actual Capri managed diagnostic:** `OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`. Native imports and HandLandmarker worked while Capri Voice ran from the managed WinForms child **without G15 STOP listener and desktop input lock**.
- **G17.7 actual Capri G15 parity diagnostic:** screenshot `OFF · DIAG G15 timeout | last_stage=opencv_loading | env_flags=00000000 | camera=OFF` after the bounded 60-second no-camera check. Here the extra features relative to G17.6 are **STOP listener thread, desktop-input cooperative lock, and unsuppressed third-party stdout during imports**. These were all enabled together, so the result does **NOT** prove which one individually caused the stall. It does strongly associate the hang with the extra G15 startup sequence, not with a bad hand model or missing cv2 installation.
- The user's uploaded startup log confirms Voice ready. **No G17.7 real camera/ACTIVE or cursor/scroll safety acceptance.**
- All untracked owner files/backups are untouched; **no package reinstalls, force-push, reset or git clean**.
- The unrelated G16+ launcher still shows `model=gemma3:4b` instead of intended Groq companion; it is not proven responsible for native startup.

## Source audit and changed ordering (the actual G17.8 runtime fix)

Previous G15 startup (problem observed): user manually types exact consent `IZINKAN KONTROL GESTUR DESKTOP G15` → Python starts daemon STOP pipe reader → acquires desktop input file lock → obtains process-local ExclusiveControl GESTURE lease → validates hand model → imports `cv2` with unfiltered Python stdout → imports `mediapipe` → initializes HandLandmarker → opens VideoCapture.

**G17.8 Capri G15 only:**

1. Validate exact G15 CLI tuning, then receive the same exact manually typed **per-session consent**. Incorrect consent **never loads native libraries** or opens a camera.
2. In the main Python thread, **before starting a STOP listener or acquiring a desktop input lock**, call `_capri_preload_dependencies`. This imports the exact allowlisted modules `cv2` and `mediapipe` in order. Import-time Python stdout/stderr are temporarily suppressed **only while importing the native dependency** (as in the G17.6 doctor that succeeded). Emit fixed newline-delimited `[C16-G172] phase=preloading_opencv`, `opencv_preloaded`, `preloading_mediapipe`, `mediapipe_preloaded` and `dependencies_preloaded` markers. Never print library exception contents, file paths or video data.
3. Only **after** both native imports return, start the existing G15 stdin STOP/EOF daemon thread. Emit `stop_listener_ready`. STOP already sent during the imports remains **buffered on the redirected pipe**; the listener reads it once active. Give it a bounded 50ms opportunity to process a queued Stop before acquiring input lock. On STOP, return `operator_stop` without opening a camera or input lock. **An OS-level import already in progress cannot be interrupted immediately**; Stop will be honored after it returns. The system still uses F12 during an armed session and preserves the existing stop/release guards.
4. Acquire the unchanged cooperative desktop input lock, obtain the unchanged ExclusiveControl lease, validate the unchanged model, then pass the **already imported** `cv2_module` and `mp_module` into `run_g14`. The runtime does not reimport them; the existing detector/camera/prearm/cursor and F12/hold/session limits remain unchanged.
5. The G14 legacy `--three-gesture-balanced/fast` CLI still uses its original direct import and consent flow. No automatic camera start, no cloud frames, no keyboard injection, no gesture-to-Mic, no G19/G20 UI settings have been added.

**Failure semantics:** If native import raises an exception, the subprocess emits only `preload_failed`, `dependency_preload_failed` and fixed `[C16-G14] stopped: dependency_preload_failed;` with `camera=OFF; input=OFF`, so Capri's existing exact stop-reason parser can show **OFF** without exposing native paths. If native import truly hangs, a stage shows the precise preload step rather than misleadingly claiming input lock or camera active. The real G15 process is **not forcibly killed**, because active sessions may hold synthetic inputs in other branches.

**Hypothesis, not a claim of success:** Preloading before the STOP thread/file lock, and suppressing third-party stdout, matches the part of G17.6 that was actually successful. Since G17.7 enabled three variables together, G17.8 is a narrowly scoped remediation for the combination; it does not prove the individual causality or that Windows native camera/scroll now works.

## Code/tests and acceptance target (PENDING owner Windows)

- `satou/control/gesture_runtime_g14.py`: one approved native preload helper, G15-only reordered startup; legacy and input safety preserved.
- `apps/satou-desktop/CapriGestureStartupPolicy.cs`: fixed preloading and STOP stages with existing Night City colors/style; per-stage elapsed timer from G17.7 preserved.
- `tests/test_c16_g178_prelock_native_import.py`: **10 fake-only** tests including exact consent/no import before consent, CV2→MediaPipe ordering before lock, returned module injection, STOP buffered during preload (no camera or lock), native error sanitization, legacy behavior and no native input.
- Existing `tests/test_c16_g15_capri_gesture_settings.py` and `test_c16_g172_startup_stop_lifecycle.py` updated with a fake preload return for their mocked main() flows, avoiding accidental actual CV2 imports in the offline test suite.
- Curated bundle expected **692 tests** (previous 682+10); desktop smoke adds **5**, expected **691 checks** (previous 686+5). **Neither new G17.8 test count is yet owner-verified.**

## Windows verification — offline first

Close any previous Capri/gesture child before switching branch. Do NOT clear owner's untracked files/backups; do not use `git clean`, `reset --hard`, `git add .`, or force-push.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-8-prelock-native-import

python -m unittest discover -s tests -p "test_c16_g178_prelock_native_import.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Targets: **10/10 G17.8**, **692/692 curated offline**, **691/691 smoke**, build success (the old CS0649 warning may remain). If any offline test fails, **DO NOT** start real gesture. Return the exact sanitized failing test output for revision.

## Single controlled native test only after offline passes

```powershell
.\Start-Capri-Full.cmd
```

Wait for `Siap menerima input F9`, open Settings → CAPRI AVATAR → Gesture Control and keep Left Hold OFF, Right Hold OFF, Scroll ON, Speed Balanced. Use an empty Notepad and close sensitive work. Type exact `IZINKAN KONTROL GESTUR DESKTOP G15` into its one-session input and click **START GESTURE exactly once**. **Do not run the diagnostic buttons at the same time**.

Expected stages in order (some may be too fast to observe): `STARTING · Izin sesi diterima Python` → `Memuat OpenCV sebelum input lock` → `OpenCV sudah dimuat` → `Memuat MediaPipe sebelum input lock` → `MediaPipe sudah dimuat` → `Dependensi lokal siap; memasang pengaman G15` → `Pengaman STOP aktif` → `Memeriksa kendali input Windows` → `Menyiapkan detektor tangan` → `Meminta akses kamera` → `CAMERA ON` → `ACTIVE`.

If it reaches ACTIVE, test open palm freezes/releases, index-only slowly moves the cursor, fist scrolls without moving cursor, then **F12/Stop releases everything**, and record OFF reason/audit counts. **Do not mark G17 native accepted until actual camera/input/stop all pass**.

If a stage remains STARTING for an unusually long time, record exact stage and now **per-stage elapsed seconds**, then click STOP and record `OFF · ... stop_at=`. The Python native import still cannot be safely interrupted mid-call; do **not** forcibly terminate an active session with potential mouse holds. Do not spam Start/Stop. If `preloading_opencv` still hangs, investigate raw native output and process scheduling separately; don't blindly reinstall dependencies.

## Handoff

Update [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md), [PROJECT_STATUS](PROJECT_STATUS.md) and README with only observed Windows evidence after each owner run. **G17.7 offline owner PASS; G17.7 managed diagnosis TIMEOUT; G17.8 implementation committed and native Windows acceptance PENDING.** G18–G25 feature work remains on hold.
