# C16-G17.7 — Investigate G15 STOP thread + desktop input lock after G17.6 managed doctor PASS

**Date:** 2026-11-27 WIB. **Branch:** `feature/c16-g17-7-g15-lock-thread-isolation`. **Parent:** `feature/c16-g17-6-managed-startup-audit`. **Status: implementation committed, new G17.7 Windows QA PENDING; native Gesture still BLOCKED.**

## Actual owner G17.7 Windows outcome — 2026-11-27

**Verified G17.7 offline:** focused **8/8 PASS**, gesture offline **682/682 PASS** (camera OFF/cursor moves 0/cloud OFF), desktop smoke **686 checks/0 failures PASS**, .NET build PASS with existing CS0649 only. The real Night City Capri screenshot after clicking **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA** showed exactly **`OFF · DIAG G15 timeout | last_stage=opencv_loading | env_flags=00000000 | camera=OFF`**. This occurred after the diagnostic's bounded 60 seconds, **without ever opening the camera or injecting input**.

The prior G17.6 managed doctor (without the G15 STOP thread/input lock/unsuppressed stdout combination) succeeded at `landmarker_closed`. **Individual root cause is NOT established** because G17.7 varied three conditions together. It DOES justify a narrowly scoped *real runtime* change in successor `feature/c16-g17-8-prelock-native-import`: after manual G15 consent, load OpenCV and MediaPipe on the main thread before any STOP reader/input lock, with fixed stage messages and temporary import stdout/stderr suppression; then reuse modules during the approved G15 session. **G17.8 native acceptance remains pending.** See [G17.8 QA](C16_G178_PRELOCK_NATIVE_IMPORT_FIX_QA_20261127.md) and [tracker](C16_GESTURE_PROGRESS_TRACKER.md). No G17 native checkpoint yet.

## Actual Windows G17.6 findings (acceptance source)

The owner successfully checked out G17.6, preserving unrelated untracked backups, and verified:
- **10/10** focused G17.6 unittest PASS; **674/674** offline gesture PASS, camera OFF, cursor moves 0, cloud OFF; **682/682** desktop smoke PASS; WinForms `.NET build` succeeds with the **preexisting** CS0649 warning.
- `.\\Start-Capri-Full.cmd` reached `Siap menerima input F9`, with launcher still selecting `model=gemma3:4b` (separate provider route issue, not proven causal).
- Most importantly, the actual Night City Settings screenshot after clicking **DIAGNOSA STARTUP · TANPA KAMERA** shows **`OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`**. This proves managed Voice → WinForms → the gesture Python venv, redirected stdin/stdout, model validation, OpenCV+MediaPipe imports and HandLandmarker creation/closure all completed **under managed Capri** without camera.
- The G17.6 screenshot is from **doctor only**, not from a new full G15 camera start. The latest previous native G15 screen in G17.5 was `STARTING · Mengimpor OpenCV (cv2) · 89s`; that 89s was **total process time**, not measured cv2 import duration.
- **G17 native camera, cursor/scroll and Stop safety are NOT accepted.** No new `camera_active` or `input_armed` evidence.

## Source-audit diagnosis: what does G15 do differently?

G17.6 managed doctor **does not** launch the actual G15 STOP-listener thread, acquire `DesktopInputLock`, or establish a gesture-only `ExclusiveControl` lease. Its imports are wrapped in redirected stdout suppression. G15's real `run_g14` performs all of these before OpenCV import. The different behavior, not missing Python packages or broken model files, is the next useful isolation target. The exact cause is still unknown; do **not** claim any one lock/thread is at fault.

Source details:
- `satou/control/gesture_runtime_g14.py` `main` reads explicit one-session G15 consent, spawns a daemon thread reading further stdin STOP/EOF, then calls `run_with_input_lock(one_session)`, creates an `ExclusiveControl` local gesture lease, validates model and invokes `importlib.import_module("cv2")` and then MediaPipe before it ever calls `VideoCapture`.
- `satou/control/desktop_input_lock_g7.py` uses an OS-managed one-byte cooperative file lock. It should be held by only one gesture/PC session. It is **not** permission to control Windows. Do not delete the lock file to bypass contention.
- `CapriGestureProcess.cs` emits a status timer based on launch timestamp; previous 89s could not distinguish process setup from import. G17.7 now measures the **current phase duration** by updating the phase timestamp for each exact marker.

## Implemented G17.7

1. **New diagnostic-only CLI argument** `--offline-g15-lock-parity` in `satou.control.gesture_launch_parity_g176`: requires fixed internal nonconsent token `AUDIT STARTUP G176`, starts a G15-like daemon stdin STOP listener, acquires the **real cooperative input lock**, validates the same local model and imports OpenCV/MediaPipe and initializes/closes HandLandmarker. Unlike G17.6, does NOT suppress third-party stdout on G15-parity imports to test that remaining difference; C# still refuses to display unknown stdout lines. No real camera, frame reading, cursor buttons, scrolling, mic or cloud. Diagnostic owner has no mouse input to release, so **only that diagnostic child** may be terminated by the existing 60s doctor timeout; lock is released by OS.
2. **Second Night City button:** **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA** on Settings → CAPRI AVATAR → Gesture Control. `CapriGestureProcess.DiagnoseG15Parity` guards against overlap with the true gesture session or the existing G17.6 doctor. Status shows `OFF · DIAG G15 <ready|timeout|probe_failed|...> | last_stage=<fixed_stage> | env_flags=<8-bit> | camera=OFF`. Stop/Release can cancel only the diagnostic when it is active. G15 consent textbox remains unchanged and is not used by either doctor button.
3. **C# pure policy/smoke:** add allowlisted `stop_listener_ready`, `input_lock_acquired`, `lock_denied`, `operator_stop` stage labels and the hardcoded G15 parity argument. No arbitrary Python stdout/paths shown.
4. **Duration correction** in `CapriGestureProcess.Status`: label now counts seconds since the most recent **phase marker**, not since the child launch. The diagnostic elapsed UI remains since the doctor launch (maximum 60s).
5. **Tests:** 8 new Python fake-only tests (`test_c16_g177_g15_lock_thread_parity.py`), bringing curated offline from **674 → 682**. Four new desktop smoke assertions, target **682 → 686**. **All G17.7 Windows targets remain PENDING**, even though the previous G17.6 674/682 were actually verified.

## Safe Windows execution (offline first)

First close the previous managed Capri and verify any prior gesture session has STOPPED. No `git clean`, `reset --hard`, `git add .`, force-push, package reinstall, environment changes, or deletion of owner untracked files.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-7-g15-lock-thread-isolation

python -m unittest discover -s tests -p "test_c16_g177_g15_lock_thread_parity.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Target only:** 8 G17.7 focused tests, 682/682 curated offline, 686/686 smoke, .NET build success (old CS0649 may remain). **Do not** run a real gesture session if tests fail.

Then:

```powershell
.\Start-Capri-Full.cmd
```

- Wait for `Siap menerima input F9`. Go to **Settings → CAPRI AVATAR → Gesture Control**. Do **NOT** type G15 consent or click Start Gesture.
- Press **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA** exactly once. This checks the G15-specific STOP thread and input lock under managed Voice+WinForms, without opening camera or synthetic input. It ends or times out within about 60 seconds.
- Record the exact **OFF · DIAG G15** status including `last_stage` and `env_flags`. `lock_denied` means the cooperative input lock was unavailable. `timeout | last_stage=opencv_loading` would strongly suggest a G15-specific interaction relative to G17.6 `ready`; it would **not** yet prove the STOP listener or lock individually caused it.
- If `ready | last_stage=landmarker_closed`, both managed and G15-parity doctors can import/model-init without camera. Next diagnosis should isolate the remaining *real* G15 path differences (ExclusiveControl lease, true session, and device open) rather than rechecking Python packages. Only one controlled human-consented native attempt is appropriate after the offline gate, with left/right holds OFF, F12/Stop ready, and no valuable open application.
- If the doctor unexpectedly reports `timeout`, always stop or allow its 60s timeout; do not repeatedly trigger the button or start a real gesture while one is running.
- Keep G18–G25 pose/action mapping, future `Mulai Gesture` consent and camera-preview UI **on hold** until safe G17 native acceptance.

## Progress and rollback

G17.6 offline owner PASS and **managed doctor ready** are accepted as diagnostic milestones, but **native G17 remains blocked**. The G17.7 branch changes only gesture diagnostic, status timing, Night City diagnostic button, tests and documentation. G16 Voice, F9 Mic, Capri Chat/All Chat, G15 typed permission, F12 and real button-release/scroll safeguards unchanged. Update [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md) and [PROJECT_STATUS](PROJECT_STATUS.md) only from new owner Windows evidence. Root cause is **not proven** yet.
