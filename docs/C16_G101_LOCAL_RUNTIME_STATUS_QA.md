# C16 G10.1 — Opt-in Local Runtime Gesture Status + Capri UI contract

**Date:** 2026-11-26
**Parent:** `feature/c16-g10-local-gesture-status-contract` — owner-verified **298/298** Python offline tests.
**New branch:** `feature/c16-g10-1-local-runtime-status-observer`
**Status:** implementation committed; **new Windows Python 334/334, .NET builds and smoke tests PENDING.** No native webcam G8 smoothing results claimed.

## Implemented scope

1. **Python live status projection** — `satou/control/gesture_runtime_status_g101.py` maps actual G6.3B gate results to strictly sanitized local state transitions: OFF, PREARM, WAITING_HAND, ARMED, MOVING, PAUSED, STOPPED. Emits **only on transition**, using `GestureStatus.json()` with exactly five whitelisted fields and no private coordinates/landmarks, user data, file contents, raw exceptions or cloud calls.
2. **Safer STOPPED semantics** — STOPPED forbids further movement but conservatively says camera **MAY** remain active until the runner has completed cleanup and released the G7 lock. Only then does status change to OFF with camera=false. This corrects the previous premature camera-off status that could mislead Capri UI.
3. **Opt-in local runtime event stream** — the live gesture runner now accepts an optional inert `status_observer`. The new CLI flags are:
   - `--finger-move-prearm-status` (normal pre-arm movement + locally printed sanitized statuses);
   - `--finger-move-prearm-smooth-status` (G8 opt-in smoothing + locally printed statuses).
   They retain the **exact** one-session consent string `IZINKAN KAMERA DAN KURSOR G6.3B`, process-local gesture lease, G7 cooperative OS lock, physical F12/manual takeover checks, 12sec/400frame/45move/12px-per-axis/120px-origin limits and zero native click/drag/scroll functionality. **These ARE real webcam+cursor commands**, not QA commands. The legacy `--finger-move`, `--finger-move-prearm`, and `--finger-move-prearm-smooth` remain status-stream OFF by default.
4. **Pure zero-device UI replay** — `satou/control/gesture_status_demo_g101.py --synthetic` emits a fixed, locally generated status sequence for UI development, with no webcam, OS input or cloud.
5. **WinForms side** — `apps/satou-desktop/GestureStatusPolicy.cs` strictly parses the five-field JSON contract, rejects non-allowlisted reasons, extra fields and inconsistent permission bits, and maps phases to Indonesian UI captions. `CompanionDock.ApplyGestureStatusJson()` accepts sanitized local UI-thread status as **tooltip-only** metadata alongside the existing voice status. It **does not** start a camera, connect to a process, change the voice indicator color, request consent, or dispatch mouse/keyboard input. The actual local IPC/process output bridge into the dock has NOT yet been enabled.
6. **Safety mock QA** — new tests cover denied consent/lock, F12/manual takeover, state transition re-anchoring, stop versus cleanup, no private status payload, synthetic replay and no GUI-side permission changes. Existing Python suites are still included; the target is **334/334 in 21 curated suites** (36 incremental tests, including one corrected G10 cleanup test). The .NET smoke app now compiles `GestureStatusPolicy.cs` and checks accepted/rejected JSON.

## Owner commands (safe offline + desktop build only)

Use the existing project root in PowerShell. First check worktree before switching to avoid overwriting local edits. Never use `git clean`, `git reset --hard`, `git add -A`, move .env or delete models/gesture venv.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g10-1-local-runtime-status-observer

# OFFLINE: 21 curated suites; no webcam / no physical cursor movement.
python -m satou.control.gesture_qa_bundle_g9 --offline

# OFFLINE: print fixed sanitized JSON for future Capri dock interface.
python -m satou.control.gesture_status_demo_g101 --synthetic

# Desktop compile + smoke QA (must have .NET SDK 10 installed).
dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release
```

Expected Python target **334/334**, pending owner confirmation. The assistant's environment does not have the Windows .NET SDK, so this is NOT yet claimed as built. If the Python suite fails, run only the named suite with `python -m unittest discover -s tests -p "test_c16_g101_runtime_status_bridge.py" -v` (or the actual failed suite) and report its traceback. If .NET smoke fails, report the compiler error or failing check; do not run real webcam control on an unverified build.

## Native acceptance not automatic

Owner already verified **unsmoothed** `--finger-move-prearm`: deliberate F12 stop after 9 moves and deliberate physical mouse takeover after 17 moves, plus stop at move limit 45. Windows G10 298/298 offline was also verified. These results DO NOT prove G8 smoothing physical comfort, nor G10.1 UI streaming reliability on the live webcam. The new observer flags require operator consent and would move the real cursor; never execute automatically during build/tests, never copy full webcam content into a cloud model, and keep other desktop agents stopped. G7 only excludes other *cooperating* processes.

The next step after offline/desktop QA is one **separately consented** physical comparison for G8 smoothing, then a **local-only** dock event consumer that can accept sanitized status snapshots from a trusted process without giving either Capri cloud or the UI unrestricted camera/desktop control. Camera frames and desktop contents stay local and outside Companion cloud. Click/drag/scroll remain a separate design.

**Safety recovery:** return to `checkpoint/c16-g10-298-offline-move-safety-confirmed-20261126` if the new optional status stream is not accepted. Preserve all owner files.
