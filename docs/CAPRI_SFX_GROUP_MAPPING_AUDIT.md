# Capri SFX Group Mapping Audit

Branch: `feature/capri-voice-bank-task-audio-polish`

## Mapping policy

Each configured action group has a stable sound identity. Events inside one group share that group's cue so the sound identifies the action family rather than a random sample. Transformation is the exception: it uses a paired arrival/departure cue.

| Action group | Events | Cue | Intent |
|---|---|---|---|
| Transformation | avatar, teleport, mode, possession appear/vanish | `capri_appear` / `capri_vanish` | Entry and exit pair |
| Body | sit, lay, landing, hop, dance, sleep, wake, drag, drop | `capri_blip_1` | Physical pose and movement feedback |
| Floating Face | all `face-*` events | `capri_hack` | Face/expression state feedback |
| Interaction | headpat, avatar click, menu, chat, recommendation | `ui_hover` | Light user-interface interaction |
| Mischief | glitch, clone, fake cursor, peek, cursor chase, explore | `capri_storm` | Trick, clone and visual mischief |
| Voice | before/startup/random speech, mic, confirmation | `capri_blip_2` | Voice and listening state feedback |
| Task | task prepare/execute/step/complete/read/screenshot/OCR/find, gesture start | `capri_bolt` | Assistant action and task progress |

The seven group identities are distinct. No event in these defaults uses `random-blip`.

## Runtime coverage is a separate concern

The event catalog and defaults describe available settings; they do not prove that an event is emitted by the running application. The companion file `CAPRI_SFX_EVENT_COVERAGE.json` classifies events as `runtime`, `conditional`, or `preview-only`. In particular:

- `preview-only` means the event is exposed for preview/configuration and should not be described as a normal runtime sound.
- `conditional` means the event depends on a specific runtime path or state.
- `runtime` means the coverage inventory marks it as wired for runtime use.

Do not infer that all face expressions, mischief actions, mic events, or task subtypes will play merely because they have a configured cue. Check the coverage inventory and the relevant call site before treating an event as active.

## Important configuration migration note

`config/capri-sfx.defaults.json` is used when no user override exists. An existing `workspace/avatar/capri-sfx.json` remains authoritative and is intentionally not overwritten by this defaults change. To hear the new group mapping, review the user's SFX event list and change the per-event sound there, or reset/recreate the user SFX configuration through the application's supported settings flow.

## Validation scope

This change updates the fresh-install defaults only. It does not add missing runtime event emitters, change the global SFX master switch, enable any disabled group, or change the user's existing preferences. Audio identity is based on asset names and intended group role; subjective sound character still requires listening to the imported local WAV bank on the target PC.
