# Capri SFX Regression Checkpoint — 2026-12-07

Branch: `feature/capri-sfx-random-blip-landing`
PR: #110
Related sequence note: `docs/CAPRI_TELEPORT_LANDING_SFX_SEQUENCE_20261207.md`

This checkpoint records the known-good behavior confirmed by the user after the Face → Body Recall sit-cue fix. Use it as the baseline if a delayed or missing Capri SFX issue returns.

## 1. Relevant default settings

Source of truth: `config/capri-sfx.defaults.json`.

| Setting | Default | Notes |
|---|---:|---|
| Global SFX enabled | `false` | Defaults file ships with SFX globally off; the user's saved settings may override this |
| Global volume | `40` | 0–100 |
| Body group | `true` | Enables body-event group when global SFX is enabled |
| Transformation group | `true` | Enables transformation-event group |
| Voice group | `true` | Enables voice-event group |
| Task group | `true` | Enables task-event group |
| Floating Face / Interaction / Mischief groups | `false` | Disabled in defaults |

Relevant event defaults:

| Event | Enabled | Sound | Volume | Cooldown |
|---|---:|---|---:|---:|
| `sit` | `true` | `random-blip` | 50 | 500 ms |
| `lay` | `false` | `random-blip` | 50 | 500 ms |
| `teleport-vanish` | `true` | `capri_vanish` | 70 | 500 ms |
| `teleport-appear` | `true` | `capri_appear` | 70 | 500 ms |
| `mode-vanish` | `true` | `capri_vanish` | 70 | 500 ms |
| `mode-appear` | `true` | `capri_appear` | 70 | 500 ms |

Important: the table records shipped defaults, not a claim that the user's current `workspace/avatar/capri-sfx.json` has identical values. Do not overwrite that user file during diagnosis.

## 2. Compatibility behavior

`CapriSfxPreferences.Load()` loads the existing user file when present; otherwise it loads the defaults file.

At load time, `ApplyLegacyBodyBlipDefaults()` converts only legacy `sit` and `lay` sound selections equal to `capri_blip_1` into `random-blip` in memory. It does not rewrite the user's JSON file and does not replace other custom sounds, event toggles, volumes, cooldowns, or group settings.

## 3. Expected event behavior

1. **Ordinary sit/perch:** entering `perch` through a normal, unrelated pose transition emits the `sit` event (random blip when enabled).
2. **Teleport to seated perch:** teleport landing applies the destination pose with landing SFX suppressed, then plays `teleport-appear`. It must not emit an additional sit random blip.
3. **Face → Body via Recall after teleport:** the Recall/mode-return perch is presentation restoration, not a new sit action. It must not emit a delayed `sit` random blip.
4. **Face → Body via Recall without teleport:** same rule; the mode-reveal perch must not emit a `sit` random blip.
5. **Ordinary lay:** remains controlled by the user's `lay` event setting; shipped default is disabled.

## 4. Code paths that enforce the behavior

- `apps/satou-desktop/AvatarForm.cs`
  - Teleport completion applies the destination pose with `suppressLandingSfx: true`, then calls `PlayCapriSfx("teleport-appear")`.
  - `suppressNextTeleportSeatCue` remains pending through intermediate body poses and is consumed only when the destination seat pose is installed.
  - Normal seat transitions continue to map `perch` to the `sit` event unless suppressed.
- `apps/satou-desktop/AvatarForm.CapriLiveFace.cs`
  - `FinishModePerch()` calls `SetScenePose("perch", seated: true, onDock: true, suppressLandingSfx: true)`.
  - This specifically prevents Recall's Face → Body restoration from being misclassified as a fresh sit action.
- `apps/satou-desktop/CapriSfxPreferences.cs`
  - Holds the defaults loading and legacy compatibility behavior described above.

## 5. Regression test checklist

- [ ] Face mode → teleport to a destination that lands in `perch` → press Recall → Body: no delayed sit random blip; teleport-appear remains the arrival cue.
- [ ] Face mode → press Recall → Body without teleport: no sit random blip from the mode-reveal perch.
- [ ] Trigger an ordinary perch/sit transition outside Recall and teleport: sit random blip still plays when the relevant SFX settings are enabled.
- [ ] Verify custom user SFX settings remain intact; do not delete or replace `workspace/avatar/capri-sfx.json`.

## 6. Diagnostic order if the issue returns

1. Reproduce and identify whether the cue is triggered by Recall, teleport landing, or an ordinary perch transition.
2. Check the user's current `workspace/avatar/capri-sfx.json` and the SFX group/event toggles without overwriting the file.
3. Trace the caller of `SetScenePose` and confirm whether it should pass `suppressLandingSfx: true`.
4. Check `suppressNextTeleportSeatCue` lifecycle and the ordering of `teleport-appear`.
5. Inspect pending SFX queue/dedupe behavior only if the direct caller and suppression flags are correct.
6. Re-run the regression checklist above.

## 7. Confirmation status

The user confirmed the behavior is now correct after the Recall-path suppression fix. This is a user-confirmed behavioral checkpoint. Do not describe it as a fresh build/CI validation unless those checks are run separately.
