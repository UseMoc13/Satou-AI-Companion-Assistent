# C16-G17.2 — Capri Gesture STARTING / Stop lifecycle fix and Windows QA

**Date:** 2026-11-27 (WIB)  
**Branch:** `feature/c16-g17-2-startup-stop-lifecycle`  
**Parent:** `feature/c16-g17-1-pointer-scroll-diagnostics`  
**Status:** **SOURCE IMPLEMENTED, WINDOWS G17.2 TESTS AND NATIVE ACCEPTANCE PENDING.** Do not call real gesture start fixed without the owner’s new native evidence.

## G17.2 owner Windows update — 2026-11-27 (NOT ACCEPTED)

The actual focused test discovery ran **14** tests, all OK, versus the intended **8**, because `G14MockRuntimeTests` was imported as a `unittest.TestCase` class directly into the G17.2 test module. The curated offline command **FAILED** `observed=14; expected=8`; it was **not a 636/636 PASS**. Real Windows desktop smoke **667 checks/0 failures PASS** and .NET build PASS (old CS0649). After one manually consented Capri Start, the user observed **`STARTING · Memuat OpenCV / MediaPipe · 189s`**, without camera readiness or usable gesture. This supersedes the earlier **PENDING** acceptance for G17.2: it is **NATIVE BLOCKED**.

The next branch `feature/c16-g17-3-import-hang-diagnostics` fixes the false discovery and adds separate OpenCV/MediaPipe stage markers and a strictly offline 30s-per-module import probe. See [G17.3 QA](C16_G173_DEPENDENCY_IMPORT_HANG_QA_20261127.md) and the [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md). Do not advance to G18 while G17 native readiness remains blocked.

## Owner Windows evidence received (G17.1, actually observed)

- Successfully switched from G16 to `feature/c16-g17-1-pointer-scroll-diagnostics` while preserving unrelated untracked files/backups; no reset/clean was used.
- `python -m unittest discover -s tests -p "test_c16_g171_cursor_scroll_audit.py" -v`: **11 tests, OK**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **628/628 PASS**, camera OFF, no pointer moves, cloud OFF. Note: some mocked runtime fixture prints `[C16-G15] camera_active` even though the suite is fake-only.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **659 checks, 0 failures**.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: succeeds, only known `CS0649 SettingsForm.receiveFacts` warning.
- `.\Start-Capri-Full.cmd`: Python-managed Capri voice launcher reaches `Siap menerima input F9`. Log still shows `model=gemma3:4b` instead of desired Groq companion; treat as separate provider routing audit.
- **Native gesture failed acceptance:** In Settings → CAPRI AVATAR → Gesture Control, after typing one-session G15 approval and pressing **START GESTURE**, UI stayed at **`STARTING · Izin terkirim; kamera hanya untuk sesi ini`**. Owner waited and then pressed **STOP / RELEASE**. The gesture/camera appeared to start *only at Stop* and immediately ended. No cursor/scroll native acceptance was possible. Owner supplied two Settings screenshots (Night City controls/scroll view). **Do not mark G17 or G17.1 native accepted**.
- Screenshots also show safe defaults Left Hold OFF, Right Hold OFF, Scroll ON, and Night City theme present; feature mappings/previews from G19/G20 not yet implemented.

## Code audit and explanation (hypotheses vs established facts)

**Verified source-level issue:** G15 child called `input(f"Ketik ... untuk SATU sesi: ")` on redirected stdout, which emits an **unterminated prompt**. The subsequent exact `[C16-G15] camera_active` line can be prefixed by that prompt; `CapriGestureProcess.WatchProcessAsync` only accepts an *exact* marker, so Capri can remain at `STARTING` even if the child already opened the camera. In G17.2 the prompt is written as its **own newline-terminated line**, then `input()` reads the manual permission. G14.4 standalone terminal prompts remain unchanged. This preserves explicit per-session consent; it does not make any AI/voice output a permission.

**Not yet proven:** the user’s particular underlying delay could additionally originate from import of `cv2` / `mediapipe`, model validation/HandLandmarker initialization, Win32 input lock, camera driver open, or other device conditions. No G17.1 native child-stage trace was captured. Consequently G17.2 emits **fixed phase markers** to identify the actual waiting stage, with **elapsed time** in the Capri status; it does NOT claim to speed up MediaPipe or guarantee camera readiness.

**Stop race:** Previously G15 `run_g14` loaded model/dependencies and could initialize tracker and call `VideoCapture` after a STOP had already been requested. After consent, a local stdin listener still receives STOP during initialization; G17.2 checks `stop_requested` before model validation, after model check/dependency import, before/after tracker initialization and immediately before/after VideoCapture, plus before authorized cursor centering. If Stop arrived **before camera-open**, camera is not opened. If Stop arrived during an already-running native `VideoCapture` call, that call cannot be interrupted reliably; once it returns the capture is released in `finally`, without announcing `camera_active` or injecting cursor actions.

## G17.2 implemented changes (source)

1. `satou/control/gesture_runtime_g14.py`: new fixed `[C16-G172] phase=<token>` messages only in G15 Capri sessions: `awaiting_consent`, `consent_accepted`, `waiting_input_lock`, `lock_acquired`, `validating_model`, `loading_dependencies`, `initializing_landmarker`, `opening_camera`, `prearm`. The existing `[C16-G15] camera_active` and `input_armed` markers remain. No frame/landmark/window/cursor coordinates or private data printed. Exact typed G15 approval remains required.
2. `apps/satou-desktop/CapriGestureStartupPolicy.cs`: strict line-to-compact-UI whitelist. Unknown child messages or nonexact tokens are rejected, never shown. Live startup status shows elapsed seconds; after 15 elapsed seconds it says the session may still be loading and STOP is available. This is **not an automatic timeout**; no forced process termination while an input hold could be active.
3. `apps/satou-desktop/CapriGestureProcess.cs`: stage watcher preserves STOP authority; STARTING is explicitly a pending request, not proof the camera is ON; on operator Stop, final OFF status includes bounded `stop_at=<last_whitelisted_phase>` for diagnosis. Existing final `[C16-G17] input_audit` numeric-only counters remain unchanged.
4. Existing `tests/test_c16_g15_capri_gesture_settings.py` STOP-before-start assertion is strengthened: it now requires that no camera is opened (old behavior was to open then release).
5. New `tests/test_c16_g172_startup_stop_lifecycle.py`: 8 fake-only cases: already-stopped before startup; stop during model validation; dependency import; hand tracker creation; in-progress camera opening and cleanup; normal stage ordering; valid manual consent; wrong consent denied. Fixed curated aggregate grows from 628 → **target 636**.
6. Desktop smoke links new pure policy and adds 8 exact-token/stage/elapsed/poisoned-output checks; target grows from 659 → **667**. These are **targets, not observed G17.2 PASS**.

## Windows safe validation — step 1: offline only

Preserve your local untracked files/backups (`.env.backup`, benchmarks, experimental scripts/tests, and other owner items). Do not `git reset --hard`, `git clean`, `git add -A` or force-push.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-2-startup-stop-lifecycle
# If local branch already exists:
# git switch feature/c16-g17-2-startup-stop-lifecycle

# OFFLINE ONLY; NO real webcam or native OS injection
python -m unittest discover -s tests -p "test_c16_g172_startup_stop_lifecycle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Expected **8 tests**, **636/636 curated offline**, **667 desktop smoke**, .NET build success (known CS0649 warning). If any offline test fails, **do not start the physical gesture session**; share only sanitized failing command/output and repair G17.2.

## Windows safe validation — step 2: explicitly approved native GUI

Only if all offline tests are green:

```powershell
.\Start-Capri-Full.cmd
```

1. Wait for normal full Capri GUI and managed voice ready; open **Settings → CAPRI AVATAR → Gesture Control**. Keep Left Hold OFF, Right Hold OFF, Scroll ON, Speed Balanced; keep unrelated work closed. Current consent is still the **G15 exact phrase** `IZINKAN KONTROL GESTUR DESKTOP G15` (the future `Mulai Gesture` popup is NOT in G17.2).
2. Manually type G15 consent and click **START GESTURE exactly once**. Observe progression: `STARTING · Proses Python...` → `Menunggu konfirmasi Python` → `Izin sesi diterima Python` → `Memeriksa kendali input Windows` → `Memeriksa model tangan lokal` → `Memuat OpenCV / MediaPipe` → `Menyiapkan detektor tangan` → `Meminta akses kamera` → `CAMERA ON` → `ACTIVE` after cursor prearm. Phases may occur too fast to see; any currently visible phase and elapsed seconds are useful diagnostic evidence.
3. **Do not press Stop merely because STARTING is taking some time.** Unlike G17.1, you should see which initialization phase is waiting and how many seconds elapsed. If the phase stops changing for an unusually long period, note the exact phase and elapsed time; **Stop is always permitted**, and F12 is the emergency stop when the gesture loop is active.
4. Once actually ACTIVE: open palm freezes, index-only slowly moves cursor, fist scrolls while cursor remains still. Test F12/Stop and verify no synthetic button stays held.
5. In a **separate new consented session**, intentionally press STOP while it still says STARTING (if possible). Verify eventually **OFF · operator_stop · stop_at=<stage>**, and **no newly activated camera/preview after STOP** when STOP was processed before camera acquisition. If STOP arrives while native camera opening is underway, a short transient camera open may be unavoidable, but it must be released and no cursor action should occur.
6. Record final `OFF` reason and `M!/R!/A/T/S!` audit if present. Avoid raw camera images, personal window content, audio or local secrets. Return observed stage/elapsed/stop reason to the project tracker before marking any native milestone accepted.

## Safety and future roadmap

- Preserve G16 Night City Chat, All Chat, voice Mic, G15 permission, F12, input lock, 6px takeover, scroll cursor-fixed rule, all hold/session limits and local-only privacy.
- Do not open camera at launch or profile save. No gesture-to-LLM/Groq tools, mic automation or keyboard injection in G17.2.
- No new Night City camera preview ON/OFF, position/size options or `Mulai Gesture` typed consent yet; these remain planned G19–G20.
- G17.2 does not fix real MediaPipe/driver slow startup by itself. If stage indicates stuck `initializing_landmarker` or `opening_camera`, investigate hardware/dependency OS behavior before tuning cursor/scroll or adding mapping features.
- Separate provider observation: Capri launcher still shows `model=gemma3:4b`/`response_runtime=legacy` rather than intended Groq companion, and the unrelated requests dependency warning is not evidence of gesture cause.
- Update [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md) and [PROJECT_STATUS](PROJECT_STATUS.md) with the actual owner Windows G17.2 results after every validation; **no checkpoint is accepted at this stage**.
