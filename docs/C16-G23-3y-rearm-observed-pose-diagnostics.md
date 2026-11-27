# C16 G23.3y — Observed pose versus handoff-suppressed gesture gate

Date: 2026-11-28
Base: feature/c16-g23-3x-visible-input-diagnostics
Branch: feature/c16-g23-3y-rearm-observed-pose-diagnostics
Status: code committed. Windows QA and *physical* Discord/Steam input
acceptance PENDING. Do not merge into main as an app-input fix.

## Owner evidence (not a claim of root cause)

Owner screenshot pair (20261127-173814 and -173816) after running G23.3x:
- Gesture status stays ACTIVE; camera, inference and moves counters exist.
- INPUT LIVE contains `Pose=neutral_none Map=pause Gate=no_hand R=0/1`.
- Displayed `Moves=374` and `Moves=295` belong to two independent
  screenshots, not proof of pointer acceptance in Discord/Steam.
- Owner reports cursor stuck / mouse interaction rejected after app switch.
- G23.3x automated Windows results are owner-verified: G9 1272/1272
  offline PASS, 903/903 avatar smoke, .NET build PASS (existing CS0649).
  These tests do NOT establish physical OS mouse compatibility.

## Code-level diagnosis

The owner loop (gesture_runtime_g14.py) deliberately calls
`allow_gate_pose_during_handoff` after external pointer handoff.
While `neutral_rearm_after_handoff` is true, **only Open Palm** may
reach the live G19 mapping gate; other poses are passed as None/UNKNOWN.
This is a safety guarantee: no movement/click/scroll while a pointer
owner is uncertain.

The G23.3w diagnostic sampled *the already-suppressed gate decision*,
so `Pose=neutral_none Gate=no_hand Map=pause R=0/1` could appear even
when the camera was actually recognizing `index_only` or another pose.
It is NOT valid evidence of a camera tracking loss. A truly absent hand
may still yield neutral_none.

## G23.3y scope

1. Preserve the gate behavior and all Win32 input guards unchanged.
2. When the handoff gate **suppresses** a pose while rearm is pending,
   report the already-classified real camera pose (allowlisted IDs only),
   not the fabricated gate no-hand pose.
3. In that state label the gate `handoff` and display
   `Tahan Open Palm 150ms`. `Map` then reports the *configured rule*
   for that observed pose, **not an input action sent to Windows**.
4. In ordinary states (including actual no-hand, Open Palm delivered
   to the gate, disabled mapping, tracking gaps and output rejection)
   retain the existing G23.3w schema/meaning.
5. Keep all status updates local, read-only, throttled and strictly
   allowlisted. No OS coordinates, app names, window titles, frame data,
   mic/audio or sensitive text are exposed. No automatic rearm,
   elevation, ClipCursor release, foreground allowlist, hidden input,
   extra retries, or cloud calls.

Example prior misleading snapshot:
`INPUT LIVE | Pose=neutral_none Map=pause Gate=no_hand R=0/1 Moves=374`

New snapshot **only if camera actually sees index_only while rearm blocks it**:
`INPUT LIVE | Pose=index_only Map=move Gate=handoff R=0/1 Moves=374 · Tahan Open Palm 150ms`

If the camera truly detects no hand during handoff, expect
`Pose=neutral_none Gate=handoff R=0/1` instead. The two states are now
distinguishable.

## Expected offline Windows QA (owner must run)

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3y-rearm-observed-pose-diagnostics
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3y_windows_acceptance.ps1
git status --short --branch
```

Expected new G23.3w suite 13/13, G9 total **1275/1275**,
S15 mic tests 9/9, .NET desktop build PASS (pre-existing CS0649
warning permitted), avatar smoke **903/903**. These numbers are
targets, NOT a claim of QA being run on owner's Windows machine.

## Focused manual comparison

Only after QA and an explicit Start Gesture consent:
1. In an empty Notepad window hold an enabled cursor pose; verify
   `Pose=<selected> Map=move Gate=moving R=1/0 Moves` increases.
2. Switch via Alt+Tab to Discord **windowed**, then Steam windowed.
   Compare observed pose and gate, not just the ACTIVE marker.
3. If `Gate=handoff R=0/1`, hold **Open Palm** deliberately for 1–2s,
   then retry the moving pose. The rearm flag should become `R=.../0`.
   If `Pose` does not show `open_palm`, examine camera classification
   and frame drops before changing Windows input code.
4. If `Gate=moving` and Moves increases while the Windows pointer
   stays fixed, inspect OS cursor readback/ClipCursor in a next bounded,
   read-only diagnostic; avoid guessing that Discord alone is blocking.
5. Separately check actual pointer movement versus click/scroll
   acceptance, windowed versus fullscreen. A moving OS cursor does not
   imply that the focused app accepts SendInput mouse buttons.
6. F12 must always terminate and release held synthetic buttons.
7. Share only `INPUT LIVE` and `ACTIVE/OFF` fixed status strings and
   result of the physical action. Do not share chat contents or images.

## Boundary

This branch corrects a **confirmed diagnostic ambiguity** and improves
the explicit rearm prompt. It does **not** assert that cross-app gesture
control or Shaka PTT now works. Shaka mic remains deferred.
