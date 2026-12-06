# Capri SFX Mapping & Latency Checkpoint — 2026-12-07

Branch: `feature/capri-sfx-latency-checkpoint`
Base: `feature/capri-voice-bank-task-audio-polish`

## Scope

This is an additive checkpoint/update. Existing documentation is intentionally left unchanged. The earlier `CAPRI_SFX_GROUP_MAPPING_AUDIT.md` remains the historical mapping audit; this file records the later user-side configuration correction and the newly observed playback-latency concern.

## User-side configuration correction

The user inspected and backed up the active override:

- Active file: `workspace/avatar/capri-sfx.json`
- Backup created locally: `workspace/avatar/capri-sfx.backup.json`
- The active override takes precedence over `config/capri-sfx.defaults.json`.
- The user's edited override is local workspace state and is not included in this repository checkpoint.

Verified mapping after the user's PowerShell update:

| Group | Sound identity | Relevant enabled events observed |
|---|---|---|
| Transformation | `capri_appear` / `capri_vanish` | avatar, teleport, mode, possession appear/vanish |
| Body | `capri_blip_1` | sit, landing, hop |
| Floating Face | `capri_hack` | group remains disabled |
| Interaction | `ui_hover` | group remains disabled |
| Mischief | `capri_storm` | group remains disabled |
| Voice | `capri_blip_2` | before-speech, startup-speech, random-speech |
| Task | `capri_bolt` | task-prepare, task-execute, task-complete |

The user reports that the SFX mapping now sounds correct in practical use. This is a user-reported listening check, not an automated audio test.

## Runtime implementation findings

Reviewed current source:

- `apps/satou-desktop/CapriSfxPlayer.cs`
- `apps/satou-desktop/AvatarForm.CapriSfx.cs`
- `apps/satou-desktop/CapriSfxPreferences.cs`

The current playback path performs several operations synchronously inside `Play(...)` before starting its background playback thread:

1. Resolve and open the WAV file.
2. Validate the canonical WAV header and payload.
3. Read the complete WAV into memory.
4. Apply master/event gain by iterating over every PCM sample.
5. Create a `MemoryStream` and `SoundPlayer`.
6. Call `SoundPlayer.Load()`.
7. Only then start a dedicated thread for `PlaySync()`.

The playback itself is off the UI thread, but the preparation/load path is not explicitly offloaded or preloaded. If `Play(...)` is called from the WinForms UI/event thread, file access, sample scaling, and `Load()` can contribute to the perceived delay or temporary UI stalls. This is a concrete code-path risk, not yet a measured root-cause finding.

Other observed constraints that can make cues appear late or absent:

- The player supports one active SFX at a time. An unrelated request while a cue is playing returns `BUSY`; it is not queued.
- Only the matching transition arrival cue is queued behind its own departure cue.
- Per-event cooldown can return `COOLDOWN`.
- `TickCapriSfx()` checks active configuration on a 250 ms cadence; this is not the main playback scheduler, but should be considered when reviewing stop/config behavior.
- `SoundPlayer` device/driver startup and Windows audio scheduling may add latency independently of Capri CPU usage.

## Current diagnosis

The available source code makes synchronous SFX preparation/loading the strongest initial application-level suspect. The single-voice `BUSY` policy is a separate source of dropped/overlapped cues, not necessarily a delay. There is currently insufficient runtime telemetry to conclude that the whole Capri application is slowing down, or that CPU/RAM pressure is the root cause.

Do not label this as confirmed performance regression until timing data is collected on the user's PC.

## Proposed follow-up implementation

1. Add timestamped lifecycle measurements for request received, file read start/end, WAV validation end, gain processing end, player load start/end, playback begin/end, and final result.
2. Move preparation/loading away from the UI thread or prepare reusable clips ahead of time.
3. Cache validated PCM/audio buffers by cue and effective gain; invalidate cache when the source file or gain changes.
4. Use a small controlled playback queue with explicit priority and expiry:
   - preserve transition vanish/appear ordering;
   - prioritize task completion and important UI feedback appropriately;
   - expire stale movement/ambient cues rather than playing them late;
   - keep previews isolated from runtime playback.
5. Measure UI responsiveness and process CPU/memory alongside SFX stage timings before attributing the issue to general Capri slowdown.
6. Add tests for cache invalidation, queue ordering, expiry, busy/priority behavior, and ensuring SFX preparation does not block the UI thread.

## Acceptance criteria for the latency follow-up

- SFX request-to-playback latency is measured by stage, not guessed.
- SFX preparation does not perform disk I/O, PCM gain processing, or synchronous player loading on the WinForms UI thread.
- Repeated playback of the same cue avoids redundant file parsing and PCM processing where safe.
- Important cues are not silently lost behind unrelated short cues; stale low-priority cues are not played after their context has passed.
- Existing user configuration and the original mapping audit remain untouched.
- Build and focused tests pass, followed by a manual listening test on the target Windows PC.

## Validation status

- User-side JSON update and read-back: completed successfully.
- User-reported SFX listening check: sounds correct.
- Source inspection: completed.
- Latency root cause: not yet measured.
- Runtime optimization: not implemented in this checkpoint.
- Automated build/audio latency benchmark for this checkpoint: not run.
