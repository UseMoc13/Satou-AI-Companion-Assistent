# C16 G10.1 — Opt-in Local Runtime Gesture Status + Capri UI contract

**Date:** 2026-11-26
**Parent:** `feature/c16-g10-local-gesture-status-contract` — owner-verified **298/298** Python offline tests.
**New branch:** `feature/c16-g10-1-local-runtime-status-observer`
**Status (Windows owner QA):** .NET Release build PASS (one pre-existing CS0649 warning), desktop smoke 627/627 PASS, synthetic status demo PASS. The unified Python suite reached G10.1 projection test (16 observed/16 expected) then FAILED; 334/334 still PENDING after targeted patch. No native webcam G8 smoothing results claimed.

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

## G10.1 Windows failure and targeted correction — 2026-11-26

Owner checked out this branch successfully while preserving their **untracked personal artifacts**, including `.env.backup`, benchmarks, local audio manifest and other files. Do not delete, reset, stage or upload those files. The following commands ran:

- `python -m satou.control.gesture_qa_bundle_g9 --offline`: G6–G10 suites reported PASS, including G10's 22 cases; stopped at `test_c16_g101_runtime_status_projection.py` with `observed=16; expected=16` and a failure. As the runner previously suppressed detail, this log alone does **not** identify precisely which method(s) failed.
- `python -m satou.control.gesture_status_demo_g101 --synthetic`: printed the expected prearm → waiting_hand → armed → moving → paused → armed → stopped (camera may be active) → off (camera off) JSON sequence. Camera/cursor OFF.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release`: SUCCESS with one existing `SettingsForm.receiveFacts` CS0649 warning.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release`: `PASS: [AVATAR SMOKE] checks=627 | failures=0`.

**Confirmed code/test mismatch found in source audit:** `test_unknown_stop_reason_cannot_echo_private_data` requires a redacted unknown runtime stop reason to become `operator_stop`, whereas the prior observer passed the unknown value into the generic state-machine `event`, producing `invalid_transition`. The new observer patch maps unknown/non-string stop reasons to the preapproved `operator_stop` constant *before* passing to the state tracker; real unknown lifecycle events still fail closed as invalid transitions. No cursor movement, camera permissions, F12, manual takeover or G7 lock logic changed.

**Additional QA usability fix:** G9 offline runner now reports sanitized `test_method` names plus failure/error counts when a suite fails, without echoing raw tracebacks, file paths or arbitrary private exception contents. The original target remains **334/334** (no extra tests added). The patches were committed but are **NOT owner-tested yet**.

### Owner retest (no webcam/mouse input)

```powershell
git status --short --branch
git pull --ff-only
python -m unittest discover -s tests -p "test_c16_g101_runtime_status_projection.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

Only if this still fails, provide the sanitized method(s) output or traceback from the named suite. **Do not** run a native G8 smoothing session until offline 334/334 is green. Existing desktop build and 627/627 smoke results remain valid since these fixes touch only Python status and offline QA reporting.

## Verified G10.1 Windows acceptance — 2026-11-26

Owner ran `git pull --ff-only` on `feature/c16-g10-1-local-runtime-status-observer`, updating from `16eb8f2` to `509ef60`. After the targeted observer stop-reason redaction fix, the isolated `test_c16_g101_runtime_status_projection.py` suite passed **16/16**, including `test_unknown_stop_reason_cannot_echo_private_data`. The full curated `python -m satou.control.gesture_qa_bundle_g9 --offline` printed **21 suites PASS and total=334/334**, `camera=OFF; cursor_moves=0; cloud=OFF`.

Prior same-branch owner run of `python -m satou.control.gesture_status_demo_g101 --synthetic` printed the eight-state sanitized lifecycle and exited without camera or cursor input; `dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release` succeeded with one unrelated existing `CS0649` warning; `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release` reported **627 checks, zero failures**. The correction was Python-only and did not modify desktop code.

**Accepted:** sanitized local status projection and optional CLI status output as tested by offline mocks, plus read-only desktop parser/hook compilation and smoke. **Not accepted:** real G8 smoothed webcam motion, end-to-end live IPC from a running gesture process to the Capri dock, Windows cross-process contention involving independently started input agents, automatic real permission granting or production auto-launch. The last three remain intentionally disabled.
