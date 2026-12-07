# Capri Teleport Landing SFX Sequence — 2026-12-07

Branch: `feature/capri-sfx-random-blip-landing`
PR: #110
Stack: #108 → #109 → #110

## Confirmed working behavior

- Ordinary transitions into `perch` use the `sit` event and its random blip.
- Default `sit` and `lay` SFX use `random-blip`.
- Existing user preferences are loaded first; only legacy shipped `capri_blip_1` values for `sit` and `lay` are migrated in memory to `random-blip`. Other custom choices and preferences are preserved, and loading does not rewrite the user's JSON file.
- Teleport arrival applies the destination pose with landing SFX suppressed, then plays `teleport-appear`.
- User reports all tested SFX behavior is good except the Face → Body handoff case below.

## Face → Body handoff fix

Reproduction:
1. Switch Capri to Face mode.
2. Teleport to a destination that lands directly in `perch` (sitting).
3. Switch back to Body mode.
4. Previously, a delayed `random-blip` sit cue could play. Expected: no sit cue; the teleport's `teleport-appear` is the only arrival cue.

Change:
- `suppressNextTeleportSeatCue` is now consumed only when a `perch` or `laydown` pose is actually installed.
- Intermediate non-seat poses no longer clear the pending suppression state. This allows the teleport's suppression to survive Face-mode transitions and any intermediate Body pose restoration.
- The suppression still clears when the destination seat is installed, so it does not remain armed after the teleport landing pose is applied.

## Validation

- Source fix committed to the branch.
- Build and Windows runtime validation have not yet been run for this latest fix.
- Retest: Face mode → teleport to perch → Body mode; expect teleport-appear only, with no delayed sit random blip.
- Also retest ordinary perch after an unrelated pose transition to ensure random blip remains enabled.
