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

## S10.5-D1 Diagnostics — first real microphone benchmark (21 Nov 2026)

The user successfully recorded a 5.0-second `mic-01` sample and compared
local cached Whisper Small, CPU int8, beam=5. Results **before this
metrics fix**:

| Profile | WER | CER | STT time | Intent changes | Named target drift |
| --- | ---: | ---: | ---: | ---: | ---: |
| auto | 20% | 8.33% | 7346.853 ms | 0 | 1 |
| fixed-id | 20% | 8.33% | 3737.428 ms | 0 | 1 |

This is **one sample**, not a stable latency distribution. `auto` ran
first, so cold-first-inference and warm-cache effects may contribute.
No configuration is promoted yet.

The benchmark originally compared extracted screen target strings with
case-sensitive Python equality. Thus `Error` versus `error` could
produce a false target-drift warning even though the same text would be
searched. The scorer now treats case and repeated whitespace as equal
**for reporting only**; this does not change spoken text, UI queries,
or the F8 / TARGET / YA permissions. Changes such as `Save` versus
`Safe` remain true target drift.

The default benchmark **does not print hypotheses**. The above score
cannot reveal which word Whisper actually got wrong. If you wish to
inspect just one sample for troubleshooting, use explicit opt-in:

```powershell
$audioDir = Join-Path $env:TEMP "satou-stt-audio-private"
$manifest = Join-Path $audioDir "manifest.json"
git pull origin feature/s8-3-supertonic-local-backend

python -m unittest tests.test_stt_audio_profiles_s10_5 tests.test_voice_intent_clarity_s10_5 -v
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id
# OPTIONAL: only inspect mic-01; may print actual sensitive spoken words!
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id --inspect-id mic-01
```

`--inspect-id` prints the reference and Whisper transcription for
the chosen ID **only when explicitly requested with --run**. It does
not write the words to disk or submit them to the cloud. Review
privately and redact any personal text before sharing command output.
Do not use `--inspect-id` for routine benchmark runs.

A corrected `named_target_drift` value of 0 would indicate the
original target mismatch was only formatting (case/whitespace).
If it remains 1, the transcript has changed the target or prevented
it from being extracted; use private inspection to identify which.
WER/CER are unchanged by target-drift normalization.

For **S10.5-D2**, record multiple safe clips in id/en/mixed, rerun
each candidate across the same clips and ideally alternate profile
order. Evaluate WER and target drift first, latency second. Do not
infer a best setting from this lone sample.



## S10.5-D1.1 — Dataset expansion and reverse-order sanity check

After the Windows run of 21 Nov 2026, the first real WAV had
**WER 20%, CER 8.33%** under both Whisper Small CPU int8 profiles.
`named_target_drift` is now **0/1** under both: the previous
case-sensitive drift warning was a reporting false positive, not
an observed incorrect OCR target. The original `auto` ≈7.14s
and `fixed-id` ≈2.98s numbers come from **one sample** and profile
order `auto` then `fixed-id`. Never claim a speed winner from them.

For larger batches S10.5-D1.1 provides **`--add-sample`** to register
a new, previously recorded WAV in the existing **private** manifest
without hand-editing JSON. Registration validates each WAV and every
existing manifest entry, refuses duplicate IDs or filenames, and
atomically replaces the manifest only after all checks pass. It
does not record, transcribe, upload or print the words.

```powershell
git pull origin feature/s8-3-supertonic-local-backend
$audioDir = Join-Path $env:TEMP "satou-stt-audio-private"
$manifest = Join-Path $audioDir "manifest.json"

# Record a NEW sample; choose an unused WAV basename.
python -m scripts.record_stt_wav_s10_5 --output "$audioDir\mic02.wav" --seconds 5

# The reference must match the actual words you spoke during mic02.
$spoken = Read-Host "Kata yang benar-benar kamu ucapkan dalam mic02"
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --add-sample --id mic-02 --audio mic02.wav --language id --reference "$spoken"

python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --check
```

Change `--language` to `en` or `mixed` for a new sample in those
categories. Aim for at least 5 clips per category before interpreting
per-language WER. All audio remains local under `$env:TEMP`, outside
Git. Use non-sensitive phrases. Do not reuse names for repeat recordings.

To check **order sensitivity** without changing the active Satou
configuration, execute the exact same manifest twice with reversed
profile order:

```powershell
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id

python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles fixed-id,auto
```

Compare per-profile `median_stt_ms` and `wer` in both runs. This
does not fully eliminate caching, ambient load or warmup confounds;
it simply exposes whether the purported fixed-ID speed advantage
depends on which profile is run first. `p95_stt_ms` on a single clip
is **not** a meaningful 95th-percentile estimate.

No automatic STT selection, runtime configuration changes, or new
computer-control permissions are introduced. This CLI addition still
requires verification on the user's Windows environment.

## S10.5-D1.2 — two-language scorecard and metric/parser fixes (21 Nov 2026)

The user added `mic-02`, a real English clip, to the existing private
manifest. Two recorded clips, 10 seconds of audio total, were tested
with cached Whisper Small CPU int8, beam size 5:

| Profile | Corpus WER | Corpus CER | ID WER | EN WER | Median STT | Target drift (reported pre-fix) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| auto | 27.27% | 11.11% | 20% | 33.33% | 6111.34 ms | 1 |
| fixed-id | 36.36% | 16.67% | 20% | 50% | 2938.128 ms | 1 |
| fixed-en | 72.73% | 46.30% | 120% | 33.33% | 3806.729 ms | 2 |

The `mic-02` English reference is **"Find text errors on the screen"**.
The S10.1 deterministic literal parser recognized `on screen`
but did not treat `on the screen` as a location suffix. That allowed
"the screen" words to enter a proposed/extracted target, creating
potentially misleading target-drift reporting or wrong OCR label
grounding. S10.5-D1.2 now strips the explicit optional English article
`the` before `screen`/`window` in both literal parsers.
`Find text errors on the screen` must extract only `errors`;
English/Indonesian mixed parsing still requires the pre-existing F8,
typed TARGET and separate YA permissions to read screens.

This fix does **not** prove Whisper correctly transcribed `mic-02`.
All three profiles reported an intent-category change for that sample
before the parser fix, and the actual recognized string has not
been provided in the shared aggregate benchmark output. Run the
benchmark again, and if mismatch remains, use optional private
`--inspect-id mic-02` to compare hypothesis against the real reference.
Do not post unredacted private transcript output.

Another separate bug: the old p95 calculation used
`floor((n-1)*0.95)`, which returns the **minimum of two latencies**.
The benchmark now uses the **nearest-rank p95**, which for two
measurements is the *larger* latency. This fixes ordering but does not
make p95 statistically meaningful for n=2.

WER can legitimately exceed 100%, for example if a hypothesis
contains many insertions. Per-language error rates from one
recording should not be generalized or used to permanently change
Satou's Whisper settings.

### Rerun after the D1.2 patch

```powershell
git pull origin feature/s8-3-supertonic-local-backend
$audioDir = Join-Path $env:TEMP "satou-stt-audio-private"
$manifest = Join-Path $audioDir "manifest.json"

python -m unittest tests.test_stt_english_screen_phrase_s10_5 tests.test_stt_audio_profiles_s10_5 -v
python -m unittest discover -s tests -q
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id,fixed-en

# OPTIONAL, exposes recognized words for mic-02 locally:
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id,fixed-en --inspect-id mic-02
```

A robust S10.5-D2 decision should be based on a balanced set of
independently verified Indonesian/English/mixed clips, plus repeated
latency runs with alternated profile order. Do not infer an overall
winner from two five-second recordings.


## S10.5-D1.3 — Distinguishing STT failures (21 Nov 2026)

**Windows validation of D1.2 passed**: 22 targeted tests (21 passed,
1 skipped), 1030 full tests (1028 passed, 2 skipped).
Whisper Small (CPU int8, beam=5) ran against two real WAVs.

The user opted into `--inspect-id mic-02`. This shows the actual
failure, not just an inferred parser bug:

| Language mode | mic-02 reference / recognized phrase |
| --- | --- |
| Human reference | `Find text errors on the screen` |
| auto | `find text error on the script` |
| fixed-id | `FIND TEXT ERROR ON DESCRIPT` |
| fixed-en | `find text error on the script` |

`screen` was transcribed as `script`/`DESCRIPT`, and
`errors` as `error`. Even after the correct `on the screen`
grammar fix, the recognized utterance does **not** identify an
allowed screen location, so `route_candidate(hypothesis)` returns
`None`, while `route_candidate(reference)` returns `screen`.

This is a **lost screen intent** (failure to offer the desired
read-only tool), not evidence of an unintended scan.
The existing Clarity Guard only reviews transcripts **already
classified as screen**, and so `clarity_review_flagged = 0` is
expected for this failure. Do not add `script` or `descript`
to permitted screen-location synonyms; that could misinterpret actual
requests about programming scripts as screen-reading requests.

The audio scorecard now reports additional **diagnostic-only**
fields. They do not modify the voice runtime or tool permissions:

- `screen_intent_lost`: correct reference is a screen search, STT
  transcript fails to route to screen (e.g., mic-02 in all modes).
- `screen_target_changed`: both still route to screen but extracted
  literal labels differ (e.g., Save → Safe).
- `screen_intent_added`: correct reference did not ask for screen
  search, but STT transcript wrongly appears to request one.
- Existing `named_target_drift` includes both lost intent and target
  substitution; do not double-count these as independent samples.

**Results before this diagnostic patch**:

| Profile | Corpus WER | Corpus CER | Median STT | Intent changes | target drift |
| --- | ---: | ---: | ---: | ---: | ---: |
| auto | 27.27% | 11.11% | 3180.614 ms | 1 | 1 |
| fixed-id | 36.36% | 16.67% | 1681.288 ms | 1 | 1 |
| fixed-en | 72.73% | 46.30% | 1634.928 ms | 1 | 1 |

For two clips, nearest-rank p95 now correctly reports the larger
observed latency. None of these scores yet establish the best
language policy. The existing `requests` dependency warning did
not prevent local Whisper inference and should be investigated
separately rather than altering STT scoring.

### Verify updated diagnostics (local only)

```powershell
git pull origin feature/s8-3-supertonic-local-backend
$audioDir = Join-Path $env:TEMP "satou-stt-audio-private"
$manifest = Join-Path $audioDir "manifest.json"
python -m unittest tests.test_stt_audio_profiles_s10_5 tests.test_stt_english_screen_phrase_s10_5 -v
python -m unittest discover -s tests -q
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id,fixed-en
```

**Expected in each profile** if Whisper repeats the same recognized
words: `screen_intent_lost=1`, `screen_target_changed=0`,
`screen_intent_added=0`. More samples in `id`, `en`, and
`mixed` are needed before S10.5-D2 selects configuration. There
is no reason to re-record mic-01 or mic-02 merely because the
diagnostic fields were added.
