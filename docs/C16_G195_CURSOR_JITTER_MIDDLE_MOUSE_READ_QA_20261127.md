# C16-G19.5 — Progressive cursor jitter, camera-read diagnostics, and middle-wheel click

**Date:** 2026-11-27 (Asia/Jakarta)
**Branch:** `feature/c16-g19-5-jitter-middleclick-camera-diagnostics`
**Parent:** `feature/c16-g19-4-1-preview-pump-syntax-hotfix`
**Native Windows acceptance:** PENDING. This is not proof that camera jitter is fixed.

## Actual owner G19.4.1 evidence

Source: owner pasted Windows log `Pasted text(20261127-075926).txt` and reported physical gesture cursor still becoming more visibly jerky over time, particularly with preview minimized/closed.

- Python G19.3c **14/14 PASS**, Python G19.4 **19/19 PASS**.
- G9 curated suite **FAILED at G14.1**: `test_very_small_palm_jitter_stays_in_deadzone` (19 tests observed, one assertion failure; not all 789 passed). Exact expectation: alternating +/-0.002 normalized palm displacement should not move Windows cursor. This was introduced/exposed by G19.4's frame-time-adjusted EMA, which can reach ~0.97 alpha at sparse 100ms sampling even on tiny noisy deltas.
- .NET build **SUCCESS**, historical `SettingsForm.receiveFacts` CS0649 only. Smoke **765/0 PASS**. Capri Full reached F9-ready; startup console reported `gemma3:4b`, which is a separate provider-configuration audit, not proof that inference/rendering conflicts caused cursor symptoms.
- No frame-by-frame FPS, camera-read latency, MediaPipe inference or thermal timeline captured in the attached log. Thus **cache growth, camera driver buffering, CPU/GPU contention and perceptual effects remain unconfirmed hypotheses**.

## Static root-cause audit

1. `ThreeGestureGate._move` stores only current/filtered landmark anchors and a bounded fractional-pixel integrator. The G19.4 formula `alpha = 1 - (1 - base_alpha) ** (dt / 33.333)` can overreact to tiny reversing hand noise at long frame intervals. A motion deadzone by itself is not enough when filtered output alternates beyond its threshold. The real noise waveform has not yet been measured.
2. The G19.4 preview pacer throttles ONLY `imshow`, skeleton and `waitKey`. `cap.read()`, `tracker.detect_for_video()` and `gate.tick()` still run serially on each acquired frame in the same owner thread; minimizing/hiding the preview cannot separate camera blocking, computer-vision work, or OS input latency. This is **not a known unbounded Python frame cache**. The `@lru_cache(maxsize=1)` in preview policy only retains a Win32 DLL handle; mapped rate budgets store bounded timestamps. Native camera/backend buffering is unknown.
3. The UI offered `middle_click` in the G19.2 action list but Python `SUPPORTED_RUNTIME_ACTIONS` and C# `RuntimeActionIds` did not include it. An enabled middle mapping therefore blocked session START; it was NOT a wheel-button click. OS backend had only left/right button and wheel-scroll primitives.

## G19.5 patch — bounded scope

- **Micro-noise-aware EMA:** cap per-tick smoothing alpha at 0.45 for very small frame-to-frame normalized differences, ramping continuously to the existing 0.97 cap for larger movements. Preserve time-aware response to substantial motion; do not add growing pose/history buffers or weaken F12, Takeover, session timer, action caps, release, scroll-stationary policies.
- **Camera read measurements:** measure `VideoCapture.read()` wall time separately in a bounded EMA and maximum. Extend the existing numeric-only `[C16-G194] perf` telemetry with `read_ms=N read_peak_ms=N` for real captures. C# status parser accepts both old and exact extended numeric formats; malformed values or `read_ms > read_peak_ms` are rejected, no raw frame content or private data displayed. The timing can distinguish slow reads from inference vs preview UI; it cannot establish actual frame *age* or driver queue length. A separate freshest-frame producer / drop-old-frame experiment may be needed AFTER evidence.
- **Wheel-button middle click:** mapped `middle_click` is now **a single MOUSEEVENTF_MIDDLEDOWN + MOUSEEVENTF_MIDDLEUP SendInput tap**, NOT `scroll_wheel` and not a rotation of the wheel. Trigger-only; Hold is rejected before camera consent, rather than implicitly converted into another button. It uses the G19 rolling successful-action budget 12/30s, neutral re-arm, 1.4s cooldown, F12 and native `_single_click` UP-only recovery. Actual wheel scrolling remains dedicated `scroll_up/down/universal` actions. No keyboard, Mic, forward/backward or arbitrary tools activated.
- C# Gesture Mapping states `Klik tengah (roda)`, auto-selects Trigger-only for this action and leaves other pose/action settings intact. Existing saved v1 profiles stay readable; active middle Hold remains blocked until corrected in the mapping editor.
- **New fake-only Python QA:** `tests/test_c16_g195_cursor_middleclick_camera_metrics.py` (8 tests: exact mouse flags, partial UP recovery, parser guard, neutral/cooldown, F12, jitter and safe camera metric output). **4 new C# smoke assertions**, and curated G9 metadata updated.

## Native Windows retest (camera OFF first)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-5-jitter-middleclick-camera-diagnostics
python -m py_compile satou/control/gesture_three_modes_g14.py satou/control/gesture_mapping_gate_g193.py satou/control/gesture_mapping_profile_g193.py satou/control/gesture_preview_pacing_g194.py satou/control/gesture_runtime_g14.py satou/control/gesture_windows_input_g14.py
python -m unittest discover -s tests -p "test_c16_g141_palm_deadzone_cursor_only.py" -v
python -m unittest discover -s tests -p "test_c16_g195_cursor_middleclick_camera_metrics.py" -v
python -m unittest discover -s tests -p "test_c16_g194_session_preview_pacing.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Target only; NOT Windows verified on G19.5:** G14.1 19/19, G19.5 8/8, G19.4 19/19, G19.3c 14/14, curated 797/797 (789+8), .NET build success, C# smoke 769/0 (765+4). All new QA mocks have no real camera, OS input or cloud.

## Consented live A/B acceptance (only after all offline tests PASS)

1. Launch `.\Start-Capri-Full.cmd` on a disposable non-sensitive workspace; confirm that opening/saving settings does not start camera. Start one gesture session with the *exact* existing G15 typed consent, F12 emergency STOP available.
2. In Gesture Control, compare shown preview ~2 min, minimized preview ~2 min, then **explicit Preview OFF on a NEW consented session** ~2 min. Closing the visible preview X is still STOP, not a way to hide it.
3. Record only numeric `FPS`, `Infer ms`, `Preview ms`, **`Kamera read ms (peak)`** initially, after 1 min, and after 2 min (optionally 5 min). Note if jerking is worse slowly, stationary hand jitter, or rapid movement. Avoid recording video/images/landmarks, coordinates, personal file names.
4. Map one harmless pose to `Klik tengah (roda)`, keep Trigger ON and Hold OFF, save, then Start a NEW approved session. On a disposable test application verify **a middle-button click** occurs after open-palm rearm, NOT an up/down scroll event. Keep cursor stationary when mapping `Move cursor` OFF; then check neutral/rearm, F12, physical-button takeover. Do not test on links/actions with destructive side effects.
5. If FPS or read_ms steadily deteriorate, investigate DirectShow/backend buffering, MediaPipe processing time, and local CPU/GPU workload. If FPS and read/infer times are stable but cursor still steps, prioritize pointer quantization, landmark noise, pose switching and hand landmark/palm-specific smoothing. No premature claim of camera queue growth. Do NOT start an unsandboxed background capture agent without safety review.

**Continuity:** preserve G16 Capri Night City Chat/Mic, G17.8 input-stop stability, G19.4 manual/time-limited sessions, G19.3c recovering rate limits, user untracked backups. Never `git clean` or `git reset --hard`. [Project status](PROJECT_STATUS.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [G19.4 QA](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md).
