# C16-G19.6 — Fresh-frame capture pipeline, bounded camera queue and pointer smoothness

**Date:** 2026-11-27 Asia/Jakarta  
**Branch:** `feature/c16-g19-6-fresh-frame-capture-pipeline`  
**Parent:** `feature/c16-g19-5-1-cursor-microjitter-stability`  
**Native Windows QA:** PENDING. This patch does not establish that the residual cursor jerk is fully resolved.

## Owner evidence on parent G19.5.1 (ACTUAL)

Source: owner `Pasted text(20261127-083947).txt`, checked out G19.5.1 on Windows 11.

- `test_c16_g142_open_palm_smooth_holds.py`: **28/28 PASS**.
- `test_c16_g1951_cursor_microjitter_stability.py`: **4/4 PASS**.
- G9 curated offline: **801/801 PASS** (`camera=OFF; cursor_moves=0; cloud=OFF`). This is an automated synthetic regression, not a physical camera test.
- Desktop .NET build **SUCCESS**, historical `SettingsForm.receiveFacts` `CS0649` warning only.
- Desktop smoke **769 checks / 0 failures PASS**; Capri full launcher Voice F9-ready. Owner reports actual cursor gesture is noticeably better than G19.5 but still stutters, and explicitly asks to continue improving while advancing the roadmap.
- No timed live camera FPS/Infer/Preview/read data has been uploaded. Buffer growth, driver/MediaPipe scheduling and CPU/GPU thermals remain unconfirmed.

## Architecture analysis

The existing G19.5.1 `run_g14` native camera loop executes `cap.read()` -> `cv2.flip` -> MediaPipe `detect_for_video` -> gesture `gate.tick` -> OpenCV preview `imshow/waitKey` **serially**. G19.4 throttled preview paint to ~14fps but left camera sampling tied to vision/preview work. Therefore an expensive MediaPipe frame or Windows preview paint can postpone the NEXT camera read, and any backend/driver queue (not directly inspected) might contain old frames. G19.5.1 EMA micro-jitter improvement cannot fix frame scheduling stalls.

**Hypothesis, not an established native root cause:** a fresh-frame producer can decouple capture from frame processing so the vision thread consumes the newest available camera data instead of accepting an implicit backlog.

## G19.6 changes

- New `satou/control/gesture_latest_frame_g196.py`: `LatestFrameCapture` one-slot, lock-protected latest frame reader; background daemon ONLY calls already-open `VideoCapture.read`, no MediaPipe, no pointer/keyboard injection, no screen content reading, no model/cloud. New frames replace the old pending one; `dropped` is a bounded-display numeric counter. Native reader limits virtual camera busy-spinning to <=125 reads/sec. Original camera frame is held no longer than a single-slot reference.
- Integration `satou/control/gesture_runtime_g14.py`: only local Windows G15 sessions with the real native cursor and unmodified real monotonic clock use the worker after manual typed consent and camera open. Existing mock and legacy G14 paths retain synchronous camera behavior for regression compatibility. The main thread continues to own the `ExclusiveControl` lease, prearm, F12/Stop, physical takeover, finger classification, input action rate limits, gesture pose/hold release and OpenCV preview.
- Frame acquisition within the native mode waits at most **20ms** per iteration while checking Stop/F12. If a frame's age exceeds **250ms**, it is discarded before any gesture input. If no usable frame is delivered for **750ms after running**, the session stops as `camera_frame_stalled`; first-frame camera exposure gets a bounded **2s** warmup window. Three consecutive reader failures stop with `camera_read_failed` **after the gesture gate is active**. If the new reader fails during prearm (no gesture gate/input yet), the owner thread first stops/joins that reader and safely falls back to the legacy synchronous camera path; its original 3-failure guard still applies. No fallback occurs during a hold/active gesture and no stale landmarks are replayed.
- On exit, the main thread requests reader stop and joins for **400ms** before `cap.release()`. If a blocking native read cannot finish, it FAILS CLOSED as `camera_worker_join_timeout` and avoids concurrent release/read; the subprocess exits and OS reclaims resources. Synthetic held buttons use the existing UP-only recovery path in the main thread BEFORE camera shutdown.
- Extend existing numeric-only `[C16-G194] perf` with optional `drops=N` up to 999999. C# Capri status accepts old/current strings and exact augmented string only, showing `Frame drop N`; malformed, negative, oversized, or incomplete counter lines are ignored. No images, timestamps, hand landmarks, cursor coordinates, user files or arbitrary subprocess strings are logged/displayed.
- **No changes** to G19.5.1 smoothing (alpha cap 0.28), G19.5 middle wheel-button click, mapping settings, session time/manual Stop, preview visibility settings, physical Takeover, F12, or voice/cloud permissions.
- New fake-only Python suite `tests/test_c16_g196_fresh_frame_capture.py` **13 tests** (single-slot overwrite, no frame replay, read faults, exception, thread join/fail-safe release, bounded metrics, timeouts, prearm-only camera fallback, fake Windows runtime integration). Curated QA target: **814/814**, up from owner-confirmed 801. C# status smoke +2: target **771/0**, up from owner-confirmed 769/0.

## Commands: Windows offline acceptance FIRST (camera remains OFF)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-6-fresh-frame-capture-pipeline

python -m py_compile satou/control/gesture_latest_frame_g196.py satou/control/gesture_runtime_g14.py satou/control/gesture_preview_pacing_g194.py
python -m unittest discover -s tests -p "test_c16_g196_fresh_frame_capture.py" -v
python -m unittest discover -s tests -p "test_c16_g1951_cursor_microjitter_stability.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets, not yet observed:** G19.6 **13/13**; G19.5.1 **4/4**; curated G9 **814/814**; .NET build success with historical CS0649 only; desktop smoke **771 checks/0 failures**. Any new Python/C# error blocks live gesture testing; repair forward on a new branch, never weaken F12 or silently reset owner config.

## Live A/B acceptance (only after offline QA passes)

1. Start `.\Start-Capri-Full.cmd`; separate **exact G15 typed approval** for each gesture session; F12/Stop visible. Use safe empty desktop/app for cursor tests; no live sensitive applications/transactions. Verify Voice/chat/Capri Night City stays intact.
2. Preview **ON**: note cursor feel while moving slowly, moderate sweep and stationary hand. Compare at 10s / 1min / 3min. Minimize (do not X-close) ON preview and repeat. To test hidden, **set Preview OFF, Save, Stop and Start again with fresh consent**. X on ON preview means STOP, never hidden capture.
3. Read **FPS**, **Infer ms**, **Preview ms**, **Kamera read ms (peak)**, **Frame drop** in Gesture Control. Record numbers only at 10s, 1min, 3min, then optional 5min. `Frame drop` can legitimately accumulate when capture outruns inference; it is not a permanent limit or necessarily a regression. If FPS decreases and Infer increases, analyze CPU/GPU inference budget. If camera read peaks grow, audit DirectShow settings/driver. If preview minimized affects inference despite worker, inspect UI and resource contention. If FPS steady but cursor stutters, examine step quantization, variable inference-to-input interval and hand-pose transitions (next cursor pacing milestone) rather than adding indiscriminate smoothing.
4. Trigger **F12** and **Capri STOP**, verify camera OFF and no sticky middle/left/right mouse buttons. Test physical mouse takeover, preview-X Stop, camera read failure, and app close on disposable system only. Failed native capture shutdown should not leave gesture input or camera indefinitely active.
5. Do not collect frame content, screenshots or live hand coordinates, or send data to a cloud provider for this QA. Use numeric counters and fixed reason tokens.

## Next roadmap after G19.6

**G20**: Capri Night City local confirmation popup + `/` palette entry + an explicit typed `Mulai Gesture` consent **only after** both C# and Python per-session consent are upgraded together and tests prove old text cannot bypass it. This is a distinct, safety-sensitive milestone; do not silently switch G15 consent now. Then **G21** strengthens the restricted mouse/scroll dispatcher under per-pose capability permissions; G22 forward/backward, G23 mic hold, G24 keyboard shortcuts, G25 full integration all remain gated by native F12/Stop and no stuck input acceptance. For immediate user value, prioritize **real G19.6 native smoothness and STOP stability** before G20.

**Continuity / safety:** Preserve G16 Capri Night City Voice/Chat, G19 mapping, G19.4 timer/preview, G19.5 middle-click, G19.5.1 smoothing. Preserve all untracked owner files such as `.env.backup`, `benchmarks/`, local JSON/test manifests; never run `git clean`, hard reset, mass stage or force push. [Tracker](C16_GESTURE_PROGRESS_TRACKER.md), [Project status](PROJECT_STATUS.md), [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
