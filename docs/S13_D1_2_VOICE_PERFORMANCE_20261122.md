# S13-D1.2 — Native DSP performance and speech preservation

Owner verified D1.1: 10 focused tests, WinForms build and 386 smoke
checks, full 1290 discovered OK (2 skipped). Short speech sometimes
cut ("Namaku Capri" -> "Namaku Ca") with trimming; owner did not notice
cutoffs during a subsequent trim=0 trial. Remaining audible pauses
1–2s, with some logged queue starvation longer than that. With trim=0,
three long replies measured synthesis/DSP/playback 10.47/11.71/17.78,
6.89/9.00/11.91, 11.99/14.13/22.64 seconds. One queue wait 7635ms.
Producer DSP throughput, not only queue ordering, needs improvement.
Different generated replies do not establish a controlled trim A/B test.

## Changes

- Native DSP: cached windowed-sinc table (4096 phases, at most 16 factors,
  nearest-phase error <=1/8192 source sample), same anti-alias cutoff,
  exact requested output length; factor-1 identity shortcut. WSOLA frame
  settings, pitch and speed are unchanged. Identical active layer pitches
  share a computed waveform; delay/gain still applied individually.
- Lookahead limiter vectorized using block prefix/suffix maxima and
  bounded exponential-deficit scan. Same ~2.5ms lookahead, instant attack,
  60ms release, and ceiling, within floating point roundoff.
- Conservative managed trimming now removes only exact zero PCM, retains
  minimum 150ms guard and previous max 400ms per side. Short managed
  segments (<=40 characters) always bypass trim. Legacy opt-in trimming
  unchanged. Raw metrics still estimate quiet edges using original
  threshold, so reported quiet-edge length can exceed removed silence.
- Ready-WAV logs include actual file duration and prepare_rtf (synthesis,
  gain, trimming, DSP and padding time divided by ready audio duration).
  Below 1 is desirable, but does not guarantee no audible pause. Queue wait
  excludes natural edge silence/device startup. No LLM, STT, settings
  profile, TTS model, visual, or tool permission change.
- Existing default trim=0 in .env.example unchanged. Recommend setting
  SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS=0 in local .env for consistent
  testing; do not overwrite owner .env. Optional persistent audio device
  already exists (SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE=true).
- Offline isolated synthetic kernel comparison in development environment
  (not Windows runtime, not full DSP/voice benchmark): 8s 24k samples,
  four resampling factors .5/.865/1.123/2; old 0.247–0.504s,
  new 0.038–0.074s, max test-signal absolute error ~1.82e-5.
  Old limiter ~0.239s, new ~0.0065s, max difference ~1.2e-14.
  These ratios do not predict full real-world TTS speedup.
  No additional dependencies.

## Acceptance

```powershell
git fetch origin
git switch --track origin/feature/s13-d1-2-voice-performance
python -m unittest discover -s tests -p "test_voice_performance_s13_d1_2.py" -v
python -m unittest discover -s tests -p "test_voice_studio_s13_b1.py" -v
python -m unittest discover -s tests -q
```

Seven new tests, expected 1297 total including two prior skips.
No C# changes; no need to rebuild existing D1.1 desktop binary. Run
normal conversation using same existing native preset, with trim=0:

```powershell
$env:SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS="0"
python main.py --voice --avatar --character capri
```

Repeat identity question several times, ask long multi-clause responses,
compare sound and DSP timings to D1.1. Record prepare_rtf and inter-chunk
queue wait, plus subjective pauses. Then optionally enable persistent
audio mixer and compare device overhead separately. Preserve full words
rather than aggressively deleting quiet speech. If nonzero trimming is
tested, ensure long utterances retain low-amplitude samples; short
identity response remains untouched. If gaps remain despite ready RTF<1,
consider later streaming mixer/chunk boundary improvements. If missing
phonemes still occur with trim=0, compare dry vs styled WAV to isolate
model synthesis vs DSP/playback. No assertion of live audio fix before
owner Windows testing. Resume D2 after acceptable speech continuity.
