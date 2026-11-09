# Satou v5.17-E5f-a — First-Audio Timing & Silent Piper Priming

**Design status: experimental Draft, default OFF (2026-11-09).**

## Evidence and motivation

The owner ran one local voice `Halo!` turn each for Qwen3.5 2B and
Qwen3.5 4B, using single-primary ON, E5a OFF and D3 interactive:
- Qwen2B: startup Ollama wall **1.09s**, first token **1.38s**, WAV
  dispatch **5.54s**, first Piper synthesis **3.88s**, full streaming
  + TTS **13.63s**, **21 tokens**.
- Qwen4B: startup Ollama wall **9.55s**, first token **1.80s**, WAV
  dispatch **2.14s**, first Piper synthesis **0.14s**, streaming
  + TTS **6.12s**, **14 tokens**.
- First Qwen2B attempt was interrupted by the user during a slow
  Python import chain (`KeyboardInterrupt`); not a confirmed bug.
- `RequestsDependencyWarning` was emitted (unsupported requests /
  urllib3 / charset_normalizer version combination), but both
  successful voice turns completed.

Do **not** claim Qwen4B is generally faster, better, or lower-memory
based on these two non-paired responses. Different output lengths,
synthesis text, cold first ONNX call, backend initialization, OS
cache and order all confound the comparison.

Most importantly, before E5f-a the variable `first_audio` was
recorded immediately before invoking a Python audio player; that
function still needed to import pygame, initialize mixer and call
`pygame.mixer.music.play()`. This was **not** audible TTFA.

## Changes in E5f-a

**Measured observation:**
- Keep the existing `first_audio` return field for compatibility
  with previous callers and offline tests. Profile log now labels
  it **WAV player dispatch** (not audible TTFA).
- Record a distinct `first_playback_start` field when the audio
  player's `on_speaking` callback executes, following the
  `pygame.mixer.music.play()` request. The callback is optional
  (custom test players may omit it), so unknown remains `None`.
- The new callback is closer to playback onset, but **still not a
  hardware/audio-driver timestamp** and does not guarantee when a
  person hears sound. No device loopback capture or microphone
  recording is added.
- Piper first-chunk synthesis is already measured separately by
  the existing engine; no new model call is required for timing.

**Optional startup optimization:**
- New `SATOU_PIPER_PRIME_ENABLED=false` in `.env.example`.
- Only if explicitly `true` AND `--voice` startup warmup is already
  enabled AND actual TTS backend is Piper, synthesize one short,
  **fixed public text** `Halo.` with the already-loaded Piper engine
  to a temporary WAV file, then delete it.
- The WAV is **never played**, no `pygame`, network, Ollama, screen
  or cloud calls; it is CPU-only. Errors are sanitized and do not
  interrupt normal voice startup.
- This moves the potential cold first-inference cost *to startup*.
  It is not guaranteed to reduce total work, speed up subsequent
  voice turns, or reduce RAM/VRAM.
- It is not used by CLI text replies, conversation previews, NRO
  event generation, or tool execution; those remain unchanged.

**Why silence-first:** The user wants natural companion interaction,
not repeated filler during startup. This experiment uses neither a
second LLM nor unsolicited speech.

## Windows acceptance (offline first)

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5f-first-audio-piper-probe

python -m unittest discover -s tests -p "test_v517_e5f_first_audio.py" -v
python -m unittest discover -s tests -v
```

Focuses on 12 new mocked tests for opt-out, CPU priming with temporary
WAV deletion, no playback, non-Piper backend, bad speed, empty WAV,
voice startup errors and callback-after-play semantics. No real
models, audio devices, API keys, external calls or private data.

Only after tests pass, use an **already installed** Qwen model,
and perform manually chosen test turns. Do not update private
`.env`; use temporary PowerShell variables:

```powershell
$env:SATOU_SINGLE_PRIMARY_ENABLED="true"
$env:SATOU_E5_MULTIMODEL_ENABLED="false"
$env:SATOU_RESOURCE_PROFILE="interactive"
$env:SATOU_PROFILE="true"
$env:SATOU_MODEL_CHAT="qwen3.5:2b"
$env:SATOU_PIPER_PRIME_ENABLED="false"
python main.py --voice
# Say a deliberately simple same-meaning public prompt: "Halo Satou"
# Ctrl+C once idle and note numerical first-token, WAV dispatch,
# playback-start callback, Piper synthesis and startup times.
```

To test the **opt-in** arm of the *same model*, in a new run:

```powershell
$env:SATOU_PIPER_PRIME_ENABLED="true"
python main.py --voice
```

The log should include `Piper silent prime:` before ready prompt.
It should NOT play the fixed primer sentence. Compare first turn
latency and startup latency; repeat with **reversed order** on another
pair of runs to avoid making the second run seem inherently faster.
The sample first reply might have different content length: compare
the numerical **Piper first synthesis duration** most directly, and
do not treat first audio measurements as quality ratings.

Optionally run the same two arms for the installed Qwen4B without
downloading or switching models automatically:
```powershell
$env:SATOU_MODEL_CHAT="qwen3.5:4b-q4_K_M"
# Re-run with prime=false then prime=true or reverse the order.
```

Because this is a real voice comparison, check `ollama ps` between
sessions for resource residency; use `nvidia-smi` only if available.
No automatic GPU unload is performed.

Remove the experimental overrides when finished:
```powershell
'SATOU_SINGLE_PRIMARY_ENABLED','SATOU_E5_MULTIMODEL_ENABLED',
'SATOU_RESOURCE_PROFILE','SATOU_PROFILE','SATOU_MODEL_CHAT',
'SATOU_PIPER_PRIME_ENABLED' |
ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
```

## First owner Windows run and narrow test correction (2026-11-09)

The owner ran the 12 E5f-a tests and all 1,590 tests before the
test correction:
- **Focused: 12 run, 1 failure**;
  **full suite: 1,590 run, 1 failure, 6 symlink skips** in 27.362s.
- The exact same single failure appeared in both commands:
  `test_stream_reports_dispatch_and_callback_as_different_times`.
  Its fake player incorrectly demanded a non-null `on_speaking`
  callback **for both synthesized chunks**.
- The actual `speak_token_stream` contract deliberately gives the
  callback **only to chunk #1** so voice phase and timing are updated
  once. The second chunk intentionally receives `None`.
- Commit `d5725dbcb719d226126b9e83669932b0eb2ff649` fixes
  **the test only**: checks callback exists for the first chunk,
  is absent on the second, fires exactly once, two chunks play,
  and both timing values remain ordered. No voice runtime is
  modified by this correction.

The owner also ran two successful Qwen3.5 2B voice `Halo!`
sessions using the new instrumentation:

| Observed seconds | Priming OFF | Priming ON |
|---|---:|---:|
| Ollama startup preload wall | 8.02 | 1.16 |
| Piper model preload | 0.86 | 0.79 |
| Silent Piper prime | — | 0.08 |
| STT | 0.64 | 0.63 |
| Ollama first token | 1.50 | 1.17 |
| WAV dispatch (pre-player) | 1.72 | 2.03 |
| Playback-start callback (post-play request) | 2.31 | 2.29 |
| First Piper synth | 0.14 | 0.30 |
| Total response + TTS | 5.43 | 7.87 |
| Output tokens | 14 | 21 |
| Played TTS chunks | 2 | 1 |

**Interpretation:** The priming ON session correctly printed a
0.08-second silent startup synthesis; the first playback callback
was within 0.02s of the priming OFF session. No meaningful
improvement is established, and synthesis was **already fast**
(0.14s) in the OFF arm. Crucially, the earlier separate Qwen2B
run had a 3.88s first synth without any primer, strongly
suggesting run-to-run cold/warm variability rather than a stable
inference latency bound. Priming also does not account for
different LLM output length/chunking.

Current recommendation: **leave
`SATOU_PIPER_PRIME_ENABLED=false`**. Do not optimize
for startup microbenchmarks alone. Another pre-selected,
reversed-order test is optional; do not require additional
user effort before moving to more promising resource tracing.
Neither branch directly measures audible acoustic onset or VRAM.

**Windows validation after correction (2026-11-09):**
owner ran `git pull --ff-only` to `9ed592e`; focused
`test_v517_e5f_first_audio.py` **12/12 OK** (0.017s),
full regression **1,590 tests OK (6 skipped)** in **27.421s**.
The corrected two-chunk callback test passes in both runs.
E5f-a **code/test acceptance complete**. The repeated real
latency/quality/VRAM acceptance gate remains OPEN; no guaranteed
priming speed benefit was demonstrated, so keep the flag OFF.
No cloud, model download, permission change or spontaneous voice was made.

## Acceptance gates

- [ ] 12 new offline unit tests pass on Windows
- [ ] Full regression passes (previous accepted E5e-b: 1,578 tests)
- [ ] Optional primer produces no sound and deletes temp WAV
- [ ] Callback after `music.play()` does not break ESC/voice phase state
- [ ] Default OFF preserves all existing normal audio generation
- [ ] Logs clearly distinguish dispatch, playback-start callback and
      actual audible onset (latter not measured)
- [ ] Measured A/B with and without primer, not just one fast run
- [ ] PR remains Draft; do not merge to develop without user approval

This subphase only improves diagnostics and optionally shifts first
Piper synthesis overhead into startup. It is not a complete E5f
Resource Manager, NRO voice coordinator, random event scheduler or
direct hardware TTFA instrumentation.
