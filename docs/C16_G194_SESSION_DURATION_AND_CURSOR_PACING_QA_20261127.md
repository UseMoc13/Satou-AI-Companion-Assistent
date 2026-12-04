# C16-G19.4 — Gesture session duration, time-aware cursor smoothing & preview performance

**Date:** 2026-11-27 (Asia/Jakarta)
**Branch:** `feature/c16-g19-4-session-duration-cursor-pacing`
**Parent:** `feature/c16-g19-3c-recoverable-action-rate-limits`
**Native Windows QA for THIS branch: PENDING**

## Actual owner evidence on G19.3c

The owner fetched G19.3c and provided `Pasted text(20261127-071847).txt` plus live usability feedback.

- **14 focused Python tests:** **13 PASS, 1 FAIL** (`test_directional_scroll_throttles_and_refills_without_pointer_moves`, line 150). Failure `'scroll_hold_cap' != 'up'`. The test kept the synthetic scroll pose for 30 × 350ms, while that profile's **per-pose MaxHoldMs was 3,000ms**; the test was falsely attempting to bypass a valid safety cap. Its 30-tick rearm simulation was inconsistent with the real contract; code fix re-arms every 8 ticks (2,800ms) without changing the 3s/15s safety limits.
- **G9 Python curated:** failed at that same new 14-test file, despite all earlier modules passing; thus **770/770 did NOT pass** on the owner's machine.
- **.NET desktop build:** SUCCESS (historical warning `SettingsForm.receiveFacts` CS0649 only).
- **C# avatar smoke:** **758 checks / 0 failures PASS**.
- **Capri Voice:** F9-ready. Owner says no visible Trigger action-rate limit in real use on G19.3c; actual FPS/latency wasn't measured.
- **New user request:** select session duration in minutes or until manual Stop; cursor feels progressively jerky (even if a perception effect), especially if preview minimized or closed. No empirical FPS timeline supplied, so do NOT claim frame performance regression is already verified or fixed.

## G19.4 changes

### Gesture Control UI and safe persistence

In Capri → **Settings → CAPRI AVATAR → Gesture Control**:
- New duration selection: **5 / 10 (default) / 15 / 30 / 60 minutes / Manual hingga F12/Stop**. Saved to existing `workspace/avatar/capri-gesture-preferences.json` as `SessionMinutes`.
- Explicit **Tampilkan jendela preview kamera** checkbox default ON; saves `PreviewEnabled`. When OFF, the camera/tracker **continue operating only after a new manually consented Start**, but no preview window opens. When preview is ON, X or ESC/Q still **stops** the input session (NOT stealth capture); minimization alone leaves the approved session running.
- **Critical backwards-compatibility:** old JSON missing `SessionMinutes` and/or `PreviewEnabled` is explicitly upgraded on load to **10 min and preview ON**. This prevents a missing positional JSON property becoming automatic 0-minute (manual) and hidden preview via default(T). All earlier smoothing/deadzone/action preferences persist.
- `CapriGestureProcess` passes both strict numeric flags AFTER legacy G15 settings; a G19 mapped profile suffix `--mapping-g193` still comes LAST. Invalid duration/preview codes fail BEFORE consent or camera.
- **Saving never starts the webcam.** Each Start still requires exact G15 typed approval. Active sessions are immutable snapshots; changing duration/preview while active does not hot-change any camera/input action.

### Native runtime duration

- Legacy G14 CLI still retains original **10min and 120k frame/move caps**.
- New G15/G19 approved sessions honor chosen **5/10/15/30/60min** wall-clock timeout. Timer is checked within the camera loop and G14/G19 gates; 60min is not stopped early by historical 120k-frame cap.
- **Manual = no time/frame/move quota** but does **not** remove F12/STOP, manual pointer takeover, camera read failure, invalid/exclusive lease state, 700ms tracking-gap release, action budgets, max 15s held mouse button, scroll burst limits and failsafe UP-only release. No permanent background agent or auto restart.
- A user closing preview X while it is displayed still stops the camera/input. Choosing OFF preview must be explicit before Start, with visible status in Capri.

### Actual performance work

- Existing code performed MediaPipe hand inference **and** skeleton/text overlay **and** `cv2.imshow/waitKey` sequentially on every input frame; the FPS may vary with preview state, camera driver and device load. No claim of proven cause from perception alone.
- New `PreviewPacer`: paints at most approximately **14 FPS**, independent of hand recognition/input tick, skips overlays and `imshow` while minimized or when preview explicitly disabled, and pumps native window events periodically. On Windows, cached `FindWindowW / IsIconic` checks a single known Capri preview title. It does not inspect unrelated windows or private screen data.
- New time-consistent cursor EMA in `ThreeGestureGate._move`: smoothing alpha derived from elapsed frame time relative to 33.3ms reference, clipped between 8–140ms to avoid slow-camera lag buildup and frame-duration spikes. Still bounds per-call pointer movement, deadzone, physical mouse takeover, F12, OS cursor-position readback; never bypasses consent.
- Numeric-only `[C16-G194] perf fps=N infer_ms=N preview_ms=N mode=shown|minimized|hidden` emitted at most every 10 seconds. Capri Settings status strictly parses FPS/inference/preview time with an exact anchored numeric grammar and displays it even when preview hidden. **No frames, landmarks, screen coordinates, audio or transcript content** transmitted/logged.
- This adds measurable evidence to decide if progressive jerkiness is driver FPS, high landmark inference, HighGUI window pacing, smoothing, or only perceptual. Need owner Windows A/B rather than assumptions.

### Files modified/new

- C# `CapriGesturePreferences.cs`, `SettingsForm.cs`, `CapriGestureProcess.cs`, `apps/satou-desktop-smoke/Program.cs` (+7 smoke).
- Python `satou/control/gesture_tuning_g15.py`, `gesture_three_modes_g14.py`, `gesture_mapping_gate_g193.py`, `gesture_runtime_g14.py`.
- New pure `gesture_preview_pacing_g194.py` + new fake-only `tests/test_c16_g194_session_preview_pacing.py` (**19 tests**).
- G19.3c existing test corrected to rearm at <3sec MaxHold; G9 curated allowlist & meta count updated **770 → 789**.

## Required Windows offline QA (no camera until last step)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-4-session-duration-cursor-pacing

python -m unittest discover -s tests -p "test_c16_g193c_recoverable_rate_limits.py" -v
python -m unittest discover -s tests -p "test_c16_g194_session_preview_pacing.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**TARGETS only / G19.4 NOT owner-verified**:
- G19.3c fixed **14/14**.
- G19.4 new synthetic **19/19**.
- Curated **789/789** (previous 770 +19), camera OFF / cursor_moves=0 / cloud OFF.
- Desktop smoke **765 checks / 0 failures** (previous 758 +7).
- Main desktop build SUCCESS (historic CS0649 may persist).

If any failure, capture exact failing test/stack first; **do not** proceed to live gesture until native tests pass.

## Manual performance and safety acceptance (consented, no sensitive windows)

```powershell
.\Start-Capri-Full.cmd
```

1. Open **Gesture Control** with camera OFF; check old tuning preserved; new duration reads **10min** and preview ON if profile predates G19.4. Save **5min + preview ON**; Start with freshly typed G15 consent on an empty disposable desktop. Confirm session stops at configured 5min with release, or use F12 sooner.
2. Test **Manual + preview ON**, requiring a fresh STOP then typed G15 Start. Run for >10 min if desired; **no automatic session_limit**, but F12/Stop, manual takeover, missing camera and per-hold max still stop. Press F12: input and camera OFF, no stuck mouse button.
3. Test Preview ON with camera visible for ~2min. Note Settings **FPS / Infer ms / Preview ms** after 10s and 2min; verify cursor stays smooth. **Minimize the preview** and check status changes to `minimized`, check FPS and pointer smoothness; restore and check it returns `shown`. No hidden extra camera started.
4. With a *new* approved session, choose **Preview OFF** explicitly. Confirm no OpenCV window opens; Capri status shows `Preview OFF` on start, FPS/Inference statistics still appear in the Gesture Control status, and F12/STOP reliably release/stop. No cursor action if consent never typed.
5. With preview ON, close it with X or ESC/Q; this is still **STOP**, not hide. If user wants gesture without preview, use explicit OFF setting before Start.
6. Compare `Smooth`, `Balanced`, `Responsive` on a safe empty screen after fresh Start; check whether input jitter is alleviated at low FPS. Check mouse takeover, Stop/F12, scroll cursor stationary, Trigger re-arm and Hold release.
7. Capture only fixed numeric performance labels, session status/stop reason and test outputs. Never send private camera frames, user paths, API keys or personal content. Preserve all untracked backups, never hard reset/clean.

**LIMITATIONS:** No actual Windows GPU/camera benchmark or physical hand-motion telemetry was available to the implementer. Smoothness improvement is a hypothesis pending owner A/B measurement. If FPS drops over time while preview OFF, profile MediaPipe/camera/backend next; if FPS stable but pointer jerks, study classifier transitions/landmark smoothing and Windows pointer readback next.

[Status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Prior G19.3c QA](C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md).


## Owner Windows G19.4 evidence + G19.4.1 hotfix (2026-11-27)

**Observed on `feature/c16-g19-4-session-duration-cursor-pacing` (not a PASS):**

- `test_c16_g193c_recoverable_rate_limits.py`: unittest module import **ERROR**, because `satou/control/gesture_runtime_g14.py:454` raises `SyntaxError: unmatched ')'`.
- `test_c16_g194_session_preview_pacing.py`: identical import **ERROR**; the 19 new cases did **not run**.
- G9 curated suite: prior groups report PASS, then **stops at G14 import**; **789/789 NOT confirmed**.
- `dotnet build`: **SUCCESS** with one pre-existing `CS0649` warning at `SettingsForm.receiveFacts`.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **765 checks / 0 failures PASS**, measured on **original G19.4**, not on hotfix.

**Root cause:** multiline `if preview_enabled and window_created and ...` lacked an opening parenthesis, yet finished with `)):`; Python cannot parse the runtime. It is a code syntax error, **not evidence of a cursor FPS regression**. No camera was required for this failure.

**Forward-only fix:** `feature/c16-g19-4-1-preview-pump-syntax-hotfix`, commit `034a89bb087660bf73743542caf9ded75012495b`. Added exactly one `(` after `if` in `gesture_runtime_g14.py`; preview, input and session behavior unchanged. Preserve the original G19.4 branch and the user's untracked local files/backups. **G19.4.1 Windows Python QA PENDING**.

### Owner retest — camera remains OFF

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-4-1-preview-pump-syntax-hotfix
python -m py_compile satou/control/gesture_runtime_g14.py
python -m unittest discover -s tests -p "test_c16_g193c_recoverable_rate_limits.py" -v
python -m unittest discover -s tests -p "test_c16_g194_session_preview_pacing.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets, not yet verified on the hotfix:** `14/14` focused G19.3c, `19/19` focused G19.4, `789/789` curated G9, desktop smoke `765/0`, .NET build success. Do not start real gesture input until offline tests pass; only then follow the A/B manual performance steps above with explicit consent and F12 Stop.
