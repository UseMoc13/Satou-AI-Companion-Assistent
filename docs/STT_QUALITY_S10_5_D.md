# S10.5-D1 — Controlled STT Quality Experiment (Windows, local only)

**Status:** benchmark + regression tests committed; not yet validated with
the user's current Windows WAV files. This phase does NOT replace the
working STT settings, add a router permission, or silently switch models.

## Handoff: where Satou had reached

Latest reported Windows verification (November 14, 2026):
- focused S10.5-C2 tests: **47/47 passed**;
- full regression: **1003 tests, 1 skipped**, zero failures;
- voice startup explicitly printed:
  `S10.5-C Clarity Guard: NONAKTIF (opt-in .env)`;
- the private STT transcript-pair CLI was waiting at
  `ID unik (mis. mic-01) >`.

The observed tests validate the code paths, but do **not** validate the
clarity guard on a real audio turn with the flag enabled. Complete that
separately by enabling
`SATOU_VOICE_INTENT_CLARITY_GUARD_ENABLED=true` in private `.env`,
restarting voice, and checking the `AKTIF` banner. S10.5-D1 is a
new **independent test harness**, not a declaration that C is done.

## Goal and constraints

Measure the **same existing audio recordings** using three alternative
Whisper language modes:

- `auto`: Faster-Whisper selects a detected language;
- `fixed-id`: force Indonesian;
- `fixed-en`: force English.

Start on `small`, CPU `int8` and beam size `5` (profile-mode
comparison only). Optional `--model base` or `--model tiny` performs
another separate run using that model **only if already cached**.
`local_files_only=True` forbids automatic model downloads. The
benchmark never uploads or saves recognized text, and doesn't touch
the active Satou configuration.

Output includes corpus WER/CER, median/p95 STT processing time,
language-wise scores, route-category changes, ambiguous target
warnings and mismatched screen labels. Identified failures are reported
by **sample ID only**. The benchmark doesn't run tool proposals,
UIA/OCR, or call an LLM. The `--check` mode doesn't even import
Whisper.

For meaningful evaluation, record at least 10–20 short, explicitly
spoken clips spread across Indonesian, English and mixed-language
requests. Keep a manually recorded `reference` for each clip.

## 1. Create an external private folder and sample WAV

Use PowerShell in the repository root:

```powershell
$audioDir = Join-Path $env:TEMP "satou-stt-audio-private"
New-Item -ItemType Directory -Path $audioDir -Force | Out-Null

# Mic access occurs ONLY after typing REKAM in the terminal:
python -m scripts.record_stt_wav_s10_5 --output "$audioDir\mic01.wav" --seconds 5
```

Say a non-sensitive phrase like
`Cari teks Error di layar` during the 5-second recording.
The recording is local, mono, 16 kHz PCM16. No upload/transcription or
copy is produced. The script will not overwrite an existing WAV. For
additional recordings, change `mic01.wav` to `mic02.wav`, etc.

If you already have PCM16 mono WAV recordings from a previous
benchmark, you can copy those into this private folder instead. Valid
sample rates: 16 kHz, 44.1 kHz, or 48 kHz. Duration: 0.25–20 seconds.
This experiment intentionally rejects stereo, compressed WAV, symlinks,
paths escaping the manifest directory, and audio files over 2.1 MB.

## S10.5-D1 Hotfix — 21 Nov 2026: manifest variable/schema mismatch

User's Windows D1 log confirmed:
- focused tests: **12 collected, 1 skipped, zero failed**;
- full tests: **1015 collected, 2 skipped, zero failed**;
- explicit microphone recording generated `mic01.wav` successfully
  (5 seconds, mono PCM16 16 kHz);
- `--check` and `--run` both stopped at
  `Invalid manifest/WAV` **before transcribing anything**.

The log never shows the D1 manifest being created. The PowerShell
`$manifest` variable may still refer to the older C2 text-pair file
(`satou.stt_intent_pairs.s10.5-c.v1`), or it may be unset. This is a
**probable diagnosis, not yet proven**; do not blame Whisper for it.

After the hotfix, use these commands *with the existing recording*,
without re-recording or overwriting anything:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
$audioDir = Join-Path $env:TEMP "satou-stt-audio-private"
$manifest = Join-Path $audioDir "manifest.json"
Test-Path "$audioDir\mic01.wav"
Test-Path "$manifest"

# ONLY if manifest.json does not exist:
# Replace the reference sentence below with the EXACT WORDS you
# actually spoke when recording mic01.wav. Do not guess.
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --init-manifest --audio "mic01.wav" --language id --reference "Cari teks Error di layar"

python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --check
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id
```

`--init-manifest` is a new optional one-command path to create a D1
single-sample manifest from a locally existing WAV. It validates the
WAV format **before writing**, does not upload anything, and refuses
to overwrite an existing manifest.

If `Test-Path "$manifest"` returns True, skip initialization:
use `--check` to validate it. If it is a C2 text-pair manifest,
**do not overwrite it**: choose another path, for example
`$manifest = Join-Path $audioDir "manifest-d1.json"`, then initialize.

Meaningful STT model comparison still needs 10–20 real labeled
recordings across id/en/mixed. One audio clip verifies the pipeline
only; it cannot establish which language mode is better.

## 2. Create the matching private manifest (one time)

```powershell
$manifest = Join-Path $audioDir "manifest.json"
@'
{
  "schema": "satou.stt_audio_profiles.s10.5-d.v1",
  "samples": [
    {
      "id": "mic-01",
      "language": "id",
      "reference": "Cari teks Error di layar",
      "audio": "mic01.wav"
    }
  ]
}
'@ | Set-Content -Path $manifest -Encoding UTF8
```

**Important:** The `reference` MUST match what you actually said in
that recording. If you spoke something else, edit this value before
running. After more recordings, add matching JSON sample objects
with unique IDs. Keep all files under `$env:TEMP`, **outside Git**.
Don't enter private names, passwords, customer information or
sensitive computer-screen contents.

The preceding manifest belongs to D1 and references actual WAV files.
It is *different* from the C2 text-pair manifest
(`satou.stt_intent_pairs.s10.5-c.v1`), and must not be mixed with it.

## 3. Metadata-only check, then local Whisper benchmark

```powershell
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --check

# Compare two language decisions using the SAME audio:
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id

# Optional when English clips are present:
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id,fixed-en
```

No default cloud usage is permitted by the benchmark. A model that is
not cached will give a friendly local-model error, rather than download
it. The model preload duration is reported separately as
`load_seconds`; `median_stt_ms` excludes model initialization.
Faster-Whisper's transcription segments are lazy; timings encompass
full generator consumption.

A 1-sample score is **only a smoke test**. Compare by-language WER and
target drift **plus latency** across a balanced corpus before changing
the voice runtime. There is no benchmark-triggered model selection or
automatic configuration update. Performance can vary with first-call
warmup, PC temperature, CPU load, and clip lengths.

## 4. Regression and human validation

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile scripts/benchmark_stt_audio_s10_5.py scripts/record_stt_wav_s10_5.py
python -m unittest tests.test_stt_audio_profiles_s10_5 tests.test_record_stt_wav_s10_5 -v
python -m unittest discover -s tests -q
```

Then perform the optional S10.5-C clarity guard real voice test
separately. The benchmark code never accesses Satou voice runtime hotkeys
or invokes the tool registry.

**Future S10.5-D2 decision gate:** only after the actual per-language
scores are available, decide if forcing language per turn, reducing
beam size, or comparing an already-cached smaller Whisper model is
justified. Do not guess a superior model from a synthetic test, and
do not treat Whisper's language detection confidence as correctness.
