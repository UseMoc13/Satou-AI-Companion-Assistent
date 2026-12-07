# Capri Teleport Landing SFX Sequence — 2026-12-07

Branch: `feature/capri-sfx-random-blip-landing`
PR: #110
Stack: #108 → #109 → #110

## Confirmed working behavior

- Ordinary transitions into `perch` use the `sit` event and its random blip.
- Default `sit` and `lay` SFX use `random-blip`.
- Existing user preferences are loaded first; only legacy shipped `capri_blip_1` values for `sit` and `lay` are migrated in memory to `random-blip`. Other custom choices and preferences are preserved, and loading does not rewrite the user's JSON file.
- Teleport arrival applies the destination pose with landing SFX suppressed, then plays `teleport-appear`.
- The user's Windows test reports that the other SFX behavior is now good.

## Remaining known issue — Face → Body handoff after teleport

Reproduction:
1. Switch Capri to Face mode.
2. Teleport to a destination that lands directly in `perch` (sitting).
3. Switch back to Body mode.
4. A delayed `random-blip` sit cue still plays. Expected: no sit cue; the teleport's `teleport-appear` should be the only arrival cue.

Current implementation sets `suppressNextTeleportSeatCue` at teleport completion and consumes it in `SetScenePose`. However, `SetScenePose` returns early while `exclusiveFace` is active. A later Face/Body transition may apply an intermediate non-seated pose and clear the one-shot flag before the seated pose is restored. This is the leading code-level hypothesis; the exact transition call sequence still needs tracing.

## Next fix

- Trace every `SetScenePose` call during Face → Body restoration.
- Replace the fragile one-shot clearing behavior with a teleport-arrival suppression state that survives Face-mode pose changes until the intended destination seat is restored, or is explicitly cancelled by a genuinely new user pose/action.
- Ensure the state cannot suppress a later unrelated ordinary sit/lay action.
- Add a focused regression test for teleport-to-perch while in Face mode, followed by return to Body mode.

## Validation status

- User reports the general SFX behavior is good except for the Face → Body delayed sit blip described above.
- No new build/test result is claimed for this checkpoint.
