# C16 G10.3 — Trusted synthetic Python subprocess → .NET status verification

**Date:** 2026-11-26
**Parent:** `feature/c16-g10-2-safe-local-status-ingest`
**Rollback:** `checkpoint/c16-g102-334-python-634-desktop-pass-20261126`
**New branch:** `feature/c16-g10-3-trusted-synthetic-process-bridge`
**State (owner Windows QA on 2026-11-26): G10.3 synthetic process bridge PASS; Python offline 334/334 PASS; desktop smoke 634/634 PASS; .NET Release build PASS with pre-existing CS0649 warning. G8 real webcam smoothing and live process→dock integration remain pending.**

## Why

The owner has verified **334/334 Python offline regression PASS**, **634/634 desktop smoke PASS**, and `dotnet build` success (only pre-existing `SettingsForm.receiveFacts` CS0649 warning) on the preceding G10.2 branch. G10.2 validates an in-process, **read-only**, local Gesture status parser and Capri dock tooltip hook. It does **not** yet demonstrate actual Python process stdout reaching a .NET consumer.

## Implemented G10.3

New `apps/satou-gesture-status-smoke/Satou.Gesture.Status.Smoke.csproj` and `Program.cs`:

- Explicit, one-shot Windows console bridge test: `--synthetic` is the **only** accepted command-line flag. No auto-start at desktop launch.
- Finds the repository root by existing `satou/control/gesture_status_demo_g101.py`, and runs **only** `workspace/.venv-gesture/Scripts/python.exe` (fixed location) with hard-coded `-B -E -s -m satou.control.gesture_status_demo_g101 --synthetic`. `UseShellExecute=false`; no interpolated OS commands and no cloud.
- Python synthetic generator produces eight sanitized status transitions: `PREARM → WAITING_HAND → ARMED → MOVING → PAUSED → ARMED → STOPPED → OFF`. **This is simulated state, not camera/mouse control.**
- .NET consumer applies the already-validated G10.2 `GestureStatusStreamMonitor`, enforcing exact line prefix, 5-field JSON, whitelisted reasons and transition order. A failure aborts without echoing untrusted stdout or exception content.
- Bounded whole-process timeout, no indefinite waiting for stalled stdout; kills only its own spawned child on timeout/error, without touching other Python processes.
- Expects the fixed sanitized summary `synthetic_only; camera=OFF; cursor_moves=0; cloud=OFF.` and 8 valid phases, ending with `OFF` and `camera_may_be_active=false`.

**Safety boundary:** The .NET bridge owns only the **synthetic** generator process; it does **not** run the real `gesture_finger_cursor_g6_3b` module, open any webcam, move a cursor, acquire a real Gesture control lease, send messages to Capri cloud, write private logs, or wire a process into dock UI on production startup. The dock's opt-in status-line hook remains available but unconnected to any production process. Source prefix verification is not process authentication; this harness solves provenance only by spawning the fixed local source itself.

## Windows owner QA (in order)

Preserve untracked local files. No `git clean`, `git reset --hard`, force-push or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g10-3-trusted-synthetic-process-bridge

# Existing baseline regression: all are offline, no webcam/cursor.
python -m satou.control.gesture_qa_bundle_g9 --offline

# .NET build and 634 desktop smoke checks, offline.
dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release

# NEW: real subprocess transport, but SYNTHETIC STATUS ONLY.
dotnet run --project apps/satou-gesture-status-smoke/Satou.Gesture.Status.Smoke.csproj -c Release -- --synthetic
```

Expected final G10.3 message **only after it actually passes**:

```text
[C16-G10.3] PASS: trusted_synthetic_subprocess; events=8; camera=OFF; cursor_moves=0; cloud=OFF.
```

If `local_gesture_python_not_found`, check `workspace/.venv-gesture/Scripts/python.exe`; do not install random packages or use a generic subprocess fallback. If `invalid_or_out_of_order_status` or `incomplete_synthetic_lifecycle`, stop at offline diagnosis; **do not** switch to a physical camera session.

## Remaining movement acceptance / no fake completion

The owner already confirmed an earlier **unsmoothed** prearm physical trial: F12 after 9 moves, physical mouse takeover after 17 moves, and a 45-move limit stop. Movement-only G6/G7 is functioning as an **isolated CLI experiment**. G8 adaptive smoothing remains **native-unverified** (the synthetic benchmark showed stationary RMS 2.58px → 0.34px but 37px endpoint lag). The final real hand-motion comparison must be **single-session opt-in** and started by the owner, with F12 accessible and all other pointer agents off.

After G10.3 passes, the next genuine development target is **G10.4: explicitly authorized owner-controlled local process → dock status integration**, with process lifecycle closure and G7 lease verification. Real controller launch must never follow from receiving a status message; no click/drag/scroll, no automatic webcam startup, no synthetic personal data sent to Groq.

Retain the verified G10.2 checkpoint until real G10.4 and G8 native validations are complete.

## Owner Windows verification results — 2026-11-26

The owner checked out `feature/c16-g10-3-trusted-synthetic-process-bridge` and ran the four documented commands. Exact observed terminal summaries:

- `python -m satou.control.gesture_qa_bundle_g9 --offline`: `[C16-G9] PASS: total=334/334; camera=OFF; cursor_moves=0; cloud=OFF.` All 21 curated suites passed.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release`: succeeded (one pre-existing `SettingsForm.cs` warning `CS0649`).
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release`: `PASS: [AVATAR SMOKE] checks=634 | failures=0`.
- `dotnet run --project apps/satou-gesture-status-smoke/Satou.Gesture.Status.Smoke.csproj -c Release -- --synthetic`: `[C16-G10.3] PASS: trusted_synthetic_subprocess; events=8; camera=OFF; cursor_moves=0; cloud=OFF.`

**Disposition:** G10.3 cross-process **synthetic-only** status transport accepted in owner Windows testing; no real camera, live cursor or companion dock consumer engaged. Next gate is physically testing G8 smoothing on a separate manually approved session, then implementing trusted live process ownership and display-only dock ingestion. G7 lock remains cooperative and only covers participating programs. Do not mark production Gesture integration finished.
