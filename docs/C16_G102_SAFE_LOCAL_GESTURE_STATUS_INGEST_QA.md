# C16 G10.2 — Safe Local Gesture Status Ingest (WinForms, display only)

**Date:** 2026-11-26

**Parent:** `feature/c16-g10-1-local-runtime-status-observer`

**Checkpoint:** `checkpoint/c16-g101-334-offline-627-desktop-pass-20261126`

**Current validation (owner Windows, 2026-11-26): G10.2 Python offline 334/334 PASS; desktop Release build PASS (one existing CS0649 warning); desktop smoke 634/634 PASS.** Physical G8 smoothing and production process→dock wiring remain pending.

## What was implemented

### 1. New strict read-only C# status-line monitor

`apps/satou-desktop/GestureStatusStreamMonitor.cs`

- Consumes **only** exact `[C16-G10.1] {five-field-json}` lines originating from a future **trusted local process owner**. Never accepts arbitrary MediapPipe logs, free-form chat, filenames, window names, camera coordinates or unrecognized JSON fields.
- Reuses G10.1's strict `GestureStatusPolicy.TryParse`, imposes a 700-character line cap, validates each phase's reason, and enforces the correct order **off -> prearm -> waiting_hand -> armed -> moving -> paused/stopped -> off**. No jumping directly from OFF to MOVING.
- A STOPPED state can still truthfully indicate the webcam **MAY be active**; it must not be interpreted as confirmed cleanup.
- Unexpected transport EOF/exit switches the *display* to STOPPED with conservative camera uncertainty. **Late OFF input is refused** until a trusted process owner confirms cleanup; no fake camera-off announcements.
- The monitor is a view state only. It **cannot grant consent or capability tokens, launch camera processes, press keys, move the Windows cursor, control the OS, or connect to cloud**.

### 2. Capri dock opt-in status-line hook

`apps/satou-desktop/CompanionDock.cs`

Added UI-thread-only `ApplyGestureStatusLine(string?)`, `GestureStatusTransportEnded()`, and `GestureStatusOwnerConfirmedCleanup()`. These update the **tooltip only**, preserving the existing microphone/voice indicator colors and chat behavior. The existing G10.1 `ApplyGestureStatusJson` remains intact.

**Critical scope limitation:** the actual desktop process owner is NOT yet wired to the dock. The UI does NOT launch `--finger-move-prearm` automatically, capture video, subscribe to arbitrary process output, or initiate real cursor input. The new API will only be called by a future trustworthy local process reader after separate safety review. A line prefix alone does not authenticate a process, so it is unsafe to accept status claims from cloud messages or random stdout sources.

### 3. Regression coverage

`apps/satou-desktop-smoke/Program.cs` now runs **7 additional checks**, including phase order, noise/trailing data rejection, no forged movement, STOPPED vs OFF correctness, end-of-stream freeze and release-gated reset. The smoke csproj compiles the new monitor class.

Previously observed `627/627` desktop smoke + **7 new checks** yields a new **target of 634/634** (PENDING). Python code was not modified in G10.2; the previously verified **334/334** remains the Python regression baseline and should be rerun as a safeguard.

## Windows QA — NO camera or real mouse movement

From the existing project root, inspect changes first and preserve ALL untracked owner artifacts:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g10-2-safe-local-status-ingest

# Offline Python regression; target 334/334
python -m satou.control.gesture_qa_bundle_g9 --offline

# Read-only synthetic CLI output, no webcam/mouse/PC control
python -m satou.control.gesture_status_demo_g101 --synthetic

# Native C# build / 634-check smoke target
dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release
```

Build warning `SettingsForm.receiveFacts CS0649` predates this milestone. Any **new** compile warning or error, failed smoke check, or Python test failure must be investigated before moving to live camera testing. The branch has not been merged into default/production.

## Movement completion and next controlled gate

- **Move-only camera/cursor foundation** was previously physically accepted by owner: deliberate F12 after 9 moves, deliberate manual mouse takeover after 17 moves, bounded 45-move session. It retains explicit one-time typed authorization and the cooperative G7 desktop input lock.
- **G8 smoothing remains an opt-in native experiment** and has not yet received an owner real-camera qualitative comparison. Do not infer live pointer smoothness from 180 synthetic samples (2.58px -> 0.34px RMS; synthetic endpoint lag 37px).
- After G10.2 build and smoke pass, next priorities are one owner-controlled G8 comparison session on a blank desktop with physically accessible F12, followed by a process-bound, trusted local stdout adapter to call the dock's G10.2 read-only hooks. No click/drag/scroll or automatic webcam start until separate design and consent QA.
- Do not delete or stage `.env.backup`, local model/voice data, venv files, benchmarks or untracked owner files; never `git reset --hard`, `git clean`, `git add -A` or force push.

**Rollback:** checkout the non-destructive checkpoint `checkpoint/c16-g101-334-offline-627-desktop-pass-20261126` after reviewing your worktree. Existing runtime remains unaffected by the new opt-in read-only monitor until a trusted caller is explicitly wired.

## Owner Windows acceptance results — 2026-11-26

The owner checked out `feature/c16-g10-2-safe-local-status-ingest` and ran all documented offline checks. The Python G9 allowlisted runner reported **334/334 PASS** with `camera=OFF; cursor_moves=0; cloud=OFF`. The native desktop `dotnet build` reported **BUILD SUCCESS** with the pre-existing `SettingsForm.receiveFacts` `CS0649` warning. Desktop smoke reported `PASS: [AVATAR SMOKE] checks=634 | failures=0`. This establishes the **G10.2 offline/desktop-smoke acceptance baseline**, not a physical gesture or live dock transport acceptance. No user files were deleted, staged or modified by this assistant.
