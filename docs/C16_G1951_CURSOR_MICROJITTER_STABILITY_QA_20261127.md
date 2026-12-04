# C16-G19.5.1 — Offset micro-jitter stabilization for Capri gesture cursor

**Date:** 2026-11-27 Asia/Jakarta  
**Branch:** `feature/c16-g19-5-1-cursor-microjitter-stability`  
**Parent:** `feature/c16-g19-5-jitter-middleclick-camera-diagnostics`  
**Native Windows QA:** PENDING; no real-camera smoothness claim.

## Evidence from owner's G19.5 Windows test

Owner's `Pasted text(20261127-082722).txt` after checking out G19.5:

- `python -m py_compile` returned without error.
- G14.1 focused **19/19 PASS**, G19.5 focused **8/8 PASS**.
- G9 curated **FAILED** at `test_c16_g142_open_palm_smooth_holds.py::test_jitter_below_deadzone_does_not_move`, observed 28 cases, 1 failure. Curated **797/797 was NOT achieved**; suite stopped early.
- `dotnet build` **SUCCESS** with historical `CS0649` warning for `SettingsForm.receiveFacts`; `dotnet run` smoke **769 checks, 0 failures PASS**.
- Capri full launcher reached Voice F9-ready. No live gesture FPS/inference/capture telemetry or timed native camera test attached. User still requests cursor optimization especially progressive jerkiness and when preview is minimized/closed. Thus do not conflate *regression test repair* with proof of live smoothing.

## Specific root-cause reproduction

G19.5 EMA used `noise_alpha_cap = min(0.97, 0.45 + max(0, speed - 0.003)*65)`. With `PALM_MOTION_DEADZONE=0.0012`, cursor-only palm initial anchor shifted by -0.001 and alternating `-0.001,+0.001` input every 100ms can cause filtered offset beyond 0.0012, even though input merely oscillates. It then generates an unwanted pixel move. The G14.1 test starts at center and does not exercise that initial-offset variant, explaining why G14.1 passed but G14.2 failed.

The pure Python formula was independently reproduced numerically: alpha cap 0.45 caused 1 cursor move in the 11-sample offset-wobble scenario; 0.28 caused zero in that scenario, zero in a longer 600-frame oscillation, while still accumulating intentional gradual motion of +0.00085 normalized units each 50ms. This calculation is **not camera/Windows performance evidence**.

## G19.5.1 narrow patch

- **Production code only:** `satou/control/gesture_three_modes_g14.py` lowers *small-motion* alpha cap from 0.45 to 0.28; retains previous time-aware alpha and continuously increases the cap for larger purposeful hand displacement (same coefficient 65). No new state, growing cache, threads, UI controls, input permissions, mapping logic, button injection, session duration or F12 behavior. The deadzone itself remains 0.0012.
- **New synthetic tests:** `tests/test_c16_g1951_cursor_microjitter_stability.py` (4 cases) checks initial-offset wobble, 1800 samples at 100ms (3 simulated minutes) with zero drift, genuine slow subpixel movement, and frame-time responsiveness for larger motion.
- Curated QA allowlist adds 4 cases: 797 -> **801 target**. C# smoke remains **769** since no C# file was modified.

This is *one bounded, evidence-based adjustment*; it cannot remove real camera stalls, asynchronous Windows desktop compositing jitter, thermal throttling, or lost frames. G19.5 already logs FPS/Infer/Preview plus `read_ms`/`read_peak_ms`, but no owner measurement has been received to distinguish camera pipeline versus hand-filter causes. The G19.4 preview minimizing only skips UI painting; camera capture, inference and OS input remain sequential.

## Windows test instructions (camera OFF until after tests)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-5-1-cursor-microjitter-stability

python -m py_compile satou/control/gesture_three_modes_g14.py
python -m unittest discover -s tests -p "test_c16_g142_open_palm_smooth_holds.py" -v
python -m unittest discover -s tests -p "test_c16_g1951_cursor_microjitter_stability.py" -v
python -m unittest discover -s tests -p "test_c16_g195_cursor_middleclick_camera_metrics.py" -v
python -m unittest discover -s tests -p "test_c16_g194_session_preview_pacing.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets, NOT yet Windows-verified:** G14.2 **28/28**, G19.5.1 **4/4**, G19.5 **8/8**, G19.4 **19/19**, G9 curated **801/801**, .NET build success, desktop smoke **769/0**. Any new failure must be audited before live input.

## Real camera A/B (separate consent per session, after offline QA)

Start via `.\Start-Capri-Full.cmd`; use harmless desktop, typed G15 per-session approval and F12/Stop. With preview **ON**, compare cursor slow travel and static hand over 1–2 minutes; minimize preview without closing it and compare; restart with preview explicitly **OFF** (X close of ON window is STOP, not hide). Read only fixed numeric `FPS`, `Infer ms`, `Preview ms`, `Kamera read ms (peak)` in Capri status after 10 seconds, 1 minute, 2 minutes and optionally 5 minutes. Check if FPS degrades, capture `read_ms` spikes, or jitter persists despite steady FPS. Avoid raw camera frames, coordinates, user files, device identifiers, private messages or API keys in logs. Keep manual F12/Stop/release and physical mouse takeover tests.

If FPS/latency is unstable in preview OFF, investigate camera driver buffering/MediaPipe scheduling and shared CPU/GPU pressure **next**, using those metrics, not an assumption of accumulating gesture cache. Do not add native video-reader threads or change two-hand safety until separately tested.

**Continuity:** G19.5 middle wheel-button tap and mapping remain unchanged. Preserve all prior C16 gesture safety limits, G16 Capri chat/voice UI, and user's untracked files/backups. No `git reset --hard`, `git clean`, or blanket stage. See [Project status](PROJECT_STATUS.md), [Tracker](C16_GESTURE_PROGRESS_TRACKER.md), [G19.5 QA](C16_G195_CURSOR_JITTER_MIDDLE_MOUSE_READ_QA_20261127.md).
