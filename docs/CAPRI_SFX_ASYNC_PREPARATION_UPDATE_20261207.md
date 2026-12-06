# Capri SFX Async Preparation Update — 2026-12-07

Branch: `feature/capri-sfx-latency-checkpoint`

This is an additive implementation update. The earlier mapping audit and the initial latency checkpoint remain unchanged.

## Implemented

### Non-blocking preparation

Updated `apps/satou-desktop/CapriSfxPlayer.cs`:

- WAV file access, header validation, PCM gain processing, MemoryStream creation, and `SoundPlayer.Load()` now run on a dedicated background worker.
- The call site returns `PREPARING · <cue>` while the worker prepares the sound.
- Playback remains isolated from Python/TTS audio and uses the existing dedicated worker path.
- Generation tokens prevent a stale preparation worker from reviving playback after Stop, block, or disposal.
- The active/preparing state is synchronized so periodic policy checks can also see preparation in progress.

### Bounded processed-PCM cache

- Cache key includes full asset path, file length, last-write timestamp, and effective gain.
- Repeated events using the same asset and gain can skip disk read, WAV validation, and PCM gain processing.
- Cache is bounded to 24 processed buffers and cleared when the player is disposed.
- Changed audio assets or gain values naturally produce a different cache key.

### Diagnostics

New lifecycle timing records include:

- `sfx_prepare_read_ms_<event>_<ms>`
- `sfx_prepare_cache_ms_<event>_<ms>`
- `sfx_prepare_load_ms_<event>_<ms>`
- `sfx_prepare_total_ms_<event>_<ms>`

Existing load, playback-begin/end, and failure events remain.

Updated `AvatarForm.CapriSfx.cs` so a preview in the new `PREPARING` state retains preview policy and config monitoring.

## Important behavior and limits

- The first use of a particular asset/gain can still require disk read, validation, and gain processing, but those operations no longer run on the UI/event thread.
- Subsequent matching plays can use cached processed PCM.
- `SoundPlayer.Load()` still occurs per playback on the worker; a future measurement may justify a reusable prepared-player pool.
- This update does not yet add a general priority queue. Existing one-active-SFX behavior remains, with the existing paired transition-arrival queue preserved.
- Cache is per CapriSfxPlayer instance and is not persisted to disk.
- The user workspace override `workspace/avatar/capri-sfx.json` and its backup are not modified by this code update.

## Validation status

- Source updates committed to this feature branch.
- Automated build and runtime audio test have not yet been run in this environment.
- User must run the desktop build and test first-use and repeated SFX playback on Windows.
- Inspect lifecycle logs for the timing keys above to determine whether the remaining delay is in file preparation, SoundPlayer loading, Windows audio startup, or overall application responsiveness.
