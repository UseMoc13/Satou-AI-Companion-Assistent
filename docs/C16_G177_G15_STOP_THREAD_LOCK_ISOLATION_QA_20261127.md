# C16-G17.7 — Capri G15 STOP listener / input-lock isolation audit

**Date:** 2026-11-27 Asia/Jakarta  
**Branch:** `feature/c16-g17-7-g15-thread-lock-isolation`  
**Parent:** `feature/c16-g17-6-managed-startup-audit`  
**Release state:** CODE/TESTS COMMITTED; **G17.7 Windows checks and G15 differential doctor PENDING**. Never mark G17 real gesture accepted from mock tests or no-camera preflights.

## Latest owner Windows evidence (G17.6 — verified)

- Owner safely fetched/tracked `feature/c16-g17-6-managed-startup-audit` while preserving unrelated untracked backups/project files.
- `python -m unittest discover -s tests -p "test_c16_g176_launch_parity.py" -v`: **10/10 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **674/674 PASS**, camera OFF, cursor_moves 0, cloud OFF.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **682 checks / 0 failures PASS**.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **PASS**, existing `SettingsForm.receiveFacts` CS0649 warning only.
- `.\\Start-Capri-Full.cmd` reached Capri Voice ready (F9/Whisper/Supertonic) and exited after owner termination. Separate provider discrepancy still logged `model=gemma3:4b` instead of configured Groq Companion; **not established as cause of gesture issue**.
- **Actual G17.6 Night City DIAGNOSA STARTUP · TANPA KAMERA** screenshot: `OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`. This proves WinForms under actual Voice runtime can spawn the gesture venv with redirected stdin/stdout, import G14/OpenCV/MediaPipe, instantiate/close the local model. All eight selected env *presence* flags absent; this reveals no values and does not prove no other environment variables exist.
- **No real G15 START GESTURE was demonstrated on G17.6.** The most recent real G15 failure evidence was G17.5 screenshot `STARTING · Mengimpor OpenCV (cv2) · 89s` (elapsed since child launch, not a measured cv2 import duration). Therefore the native gesture remains **BLOCKED / NOT ACCEPTED**.

## Source differential: why G17.6 did not yet prove G15 startup

Real Capri G15 child (`satou/control/gesture_runtime_g14.py main`), *after typed approval*, starts a **daemon stdin reader** that listens for `STOP GESTURE G15` or EOF, obtains `DesktopInputLock` (cross-process byte lock), constructs `ExclusiveControl` GESTURE lease, checks model file, then imports `cv2`, `mediapipe`, creates model and finally opens camera.

G17.6 doctor replicated parent WinForms environment, Python interpreter, redirected pipes, model and imports, **but did not start this persistent stdin STOP listener or obtain the cooperative input lock/lease**. Either interaction may contribute to the failure; neither has been proven to be the root cause. The desktop input lock by itself is not a system-wide driver lock and does not modify mouse state. Do not weaken/remove any safety gate based on an unproven hypothesis.

## G17.7 code change — targeted differential, no webcam

1. New `satou/control/gesture_g15_isolation_g177.py`: accepts *only* `--offline-g15-isolation <profile>` with fixed profiles `stop_listener`, `input_lock`, `both`. It requires an unrelated fixed token `AUDIT G15 G177` on redirected stdin; **the real G15 consent phrase is rejected**. The probe follows G15 startup order (STOP thread where selected → desktop lock where selected → GESTURE lease → fixed model validation → cv2/mediaPipe import → create/close same VIDEO/2-hand MediaPipe task). **No VideoCapture, video frames, mouse or keyboard injection, microphone, AI/cloud, script shell, arbitrary user paths or file changes**. The probe temporarily obtains the same cooperative desktop-input lock in the lock profiles, then always releases it. It creates the pure local lease but **never uses it for input**.
2. New `apps/satou-desktop/CapriGestureG15Doctor.cs`: on an explicit Capri UI click, launches each profile in a **separate Python process** from the actual managed WinForms application, same interpreter/working directory/redirected stdin/stdout and inherited Voice environment as START GESTURE. Tests **stop_listener → input_lock → both** sequentially and **stops at the first failure/timeout**, making differences identifiable. Each no-camera diagnostic child is bounded to **45 seconds**; user Stop can cancel. Only these safe diagnostic children can be killed on timeout; **never force-kill a real G15 gesture process with possible held input**.
3. `CapriGestureProcess` keeps one shared diagnosis guard: while G176 or G177 diagnosis is running, pressing actual START GESTURE is blocked; during live gesture, diagnosis is blocked; Stop cancels the diagnostic, or cooperatively stops real gesture as before. `SettingsForm` has another Night City-styled button **DIAGNOSA G15 · TANPA KAMERA**, wired via `AvatarForm`, alongside the old G176 doctor. Status reports per-profile fixed phases and final: e.g. `OFF · G15-DIAG timeout | profile=stop_listener | last_stage=opencv_loading | camera=OFF`. This is an example, not user result.
4. New synthetic suite `tests/test_c16_g177_g15_isolation.py` with **11 fake-only** tests for CLI/handshake, three profiles, lock denial, stop-at-start, model validation, import exceptions, tracker exceptions, fixed output. Curated offline target changes **674 → 685**. .NET desktop smoke links the new doctor and adds **8** contract checks: target **682 → 690**. **None of these G17.7 targets have yet been run by owner.**
5. No changes to active G14 gesture mapping, palm deadzone, F12, cursor motion/scroll, camera placement/preview (G19/G20 pending), Voice Mic/Chat, Groq privacy separation or G15 typed approval.

## Safe Windows validation (no camera during diagnosis)

Close any previous gesture still STARTING/STOPPING and the old Capri window before checking out the branch. Preserve all local untracked files. Do **not** run `git clean`, `git reset --hard`, `git add -A`, or reinstall packages without a targeted reason.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-7-g15-thread-lock-isolation
# If existing: git switch feature/c16-g17-7-g15-thread-lock-isolation

python -m unittest discover -s tests -p "test_c16_g177_g15_isolation.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**G17.7 expected, not yet observed:** **11 targeted**, **685 curated offline**, **690 desktop smoke**, .NET build (old CS0649 warning may remain). If any automated test fails, do not start real camera or follow further steps; report that failure first.

If tests pass:

```powershell
.\Start-Capri-Full.cmd
```

Wait for `Siap menerima input F9`. Open **Settings → CAPRI AVATAR → Gesture Control**, leave camera OFF and all G15 consent fields blank. Click **DIAGNOSA G15 · TANPA KAMERA** once. The GUI runs three bounded profiles sequentially (fast when healthy; at most 45s per individual profile, stopping at first failure). Do NOT click `START GESTURE`. The final status uses only `Result`, `profile`, `last_stage`, `camera=OFF`. A success is:

`OFF · G15-DIAG ready | profile=both | last_stage=landmarker_closed | camera=OFF`

If `stop_listener` fails while G176 was ready: investigate stdin reader and Python thread interaction. If `input_lock` fails: audit the local lock/lease path. If `both` fails after two independent passes: investigate interaction among thread, lock and G15 imports. If all pass but actual G15 remains blocked, next audit should examine timing and other real-session-only operations; do not disable STOP/F12/lock or blame OpenCV reinstall.

**No real gesture camera acceptance until verified separately**, with operator consent and safe Notepad test. Do not press actual START just to supply new logs if G177 diagnostic fails.

## Resume / checkpoint

- G17.6 **Windows offline + managed no-camera parity PASS**; G17.7 source implementation done, **Windows validation PENDING**.
- **Native G17 gesture blocked**, no accepted checkpoint; G18–G25 mappings, preview positioning/sizing, 'Mulai Gesture' consent, mic gesture PTT and keyboard shortcuts remain roadmap.
- Update `docs/C16_GESTURE_PROGRESS_TRACKER.md`, `docs/PROJECT_STATUS.md` and README on each owner acceptance. If G17.7 finds a broken profile, fix the exact cause before adding new gesture features.
