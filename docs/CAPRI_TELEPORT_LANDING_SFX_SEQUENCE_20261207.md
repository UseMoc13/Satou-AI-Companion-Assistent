# Capri Teleport Landing SFX Sequence — 2026-12-07

Branch: `feature/capri-sfx-random-blip-landing`
Base: `feature/capri-sfx-arrival-sequence` (stacked after #108 and #109)

## Intended behavior

- Ordinary transitions into `perch` use the `sit` event and its random blip.
- Ordinary transitions into `laydown` use the `lay` event and its configured cue.
- A teleport landing on `perch` or `laydown` plays only `teleport-appear`; it does not play a sit/lay cue.
- If the teleport landing occurs while Face mode prevents the body pose from being applied, returning to Body mode must not replay a delayed sit/lay cue.

## Implementation

- `AvatarForm.cs` maps ordinary perch transitions to the `sit` event rather than the separate `landing` event.
- Teleport completion applies the destination pose with landing SFX suppressed, then requests `teleport-appear`.
- The suppression flag is retained across Face/Body mode handoff and consumed when the destination seated/lying pose is next applied.
- `config/capri-sfx.defaults.json` uses `random-blip` for `sit` and `lay`.
- `CapriSfxPreferences.Load()` applies a narrow in-memory migration for existing user configurations: only the legacy shipped `capri_blip_1` value on `sit`/`lay` is converted to `random-blip`. Other custom sound selections and all enable/volume/cooldown/group/master settings are preserved. The user's JSON file is not rewritten by loading.

## Validation

- Source changes are committed to this branch.
- Automated .NET build and Windows runtime audio playback have not been run in this environment.
- On Windows, validate:
  1. Ordinary perch entry plays a varied random blip.
  2. Teleport directly to perch plays only teleport-appear.
  3. Teleport directly to laydown plays only teleport-appear.
  4. In Face mode, teleport to a seated destination, then return to Body mode; no delayed sit/lay blip should play.
  5. Existing custom SFX choices other than the legacy shipped sit/lay cue remain unchanged.
