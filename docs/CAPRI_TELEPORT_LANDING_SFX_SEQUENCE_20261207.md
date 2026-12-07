# Capri Teleport Landing SFX Sequence — 2026-12-07

Branch: `feature/capri-sfx-arrival-sequence`
Base: `feature/capri-sfx-latency-checkpoint`

## Intended behavior

When Capri completes a teleport to a seated/lying destination:

1. The teleport animation reaches its final frame.
2. Capri's final `perch` or `laydown` pose is applied.
3. The corresponding `sit` or `lay` SFX is requested at the landing moment.
4. `teleport-appear` follows the body cue.

The body cue is intentionally a landing cue, not a teleport-start cue.

## Implementation

- Reordered the teleport completion path in `AvatarForm.cs`: apply the final pose before requesting `teleport-appear`.
- Expanded the existing single-transition pending cue into a bounded queue (maximum four cues).
- If `teleport-vanish` is still active/preparing at the landing frame, queue `sit`/`lay` first and `teleport-appear` second.
- If the body cue has already started, queue `teleport-appear` behind it.
- Preserve the existing paired vanish/appear behavior for other transition types.
- Queue release is guarded against nested dequeue when `Play()` calls `Tick()`; each queued cue starts on a subsequent idle tick.
- Block/Stop clears pending cues. Duplicate pending event IDs are not added.

## Diagnostics

Queue logs now include:
- `sfx_queued_<event>_after_<active-event>`
- `sfx_queue_release_<event>_wait_ms_<elapsed>`
- `sfx_queue_full_drop_<event>`

## Validation

- Source changes committed to this branch.
- Automated .NET build and runtime audio playback have not been run in this environment.
- Validate on Windows with teleport destinations that settle into both `perch` and `laydown`.
- Confirm audible order: teleport vanish → sit/lay at landing → teleport appear.
- Check logs for queue release wait time and any `QUEUE_FULL`, `BUSY`, or `COOLDOWN` results.
- Existing user SFX JSON and backup are not modified.


## Follow-up refinement — random body blips and teleport priority

- Default `sit` and `lay` event sounds now use `random-blip` so normal seating/lying selects a varied Capri blip.
- Teleport landing applies `perch`/`laydown` with `suppressLandingSfx: true`; the normal `sit`/`lay` body cue is skipped for that transition.
- `teleport-appear` remains the sole arrival SFX after the teleport animation completes, including when the destination pose is seated or lying.
- Existing user `workspace/avatar/capri-sfx.json` is not rewritten; the defaults affect new/default configurations only.


## Follow-up — perch blips and Face/Body mode handoff

- A normal `perch` now uses the `sit` event (including physics landings), so it receives the configured random blip rather than the separate `landing` cue.
- Teleport arrival suppresses the seated body cue. The suppression is retained if Face mode prevents the landing pose from being applied, so returning to Body mode does not replay a stale sit/lay blip after the teleport.
- The teleport arrival remains the `teleport-appear` cue.
