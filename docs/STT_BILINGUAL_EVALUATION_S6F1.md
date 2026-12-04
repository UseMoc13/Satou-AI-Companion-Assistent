# Satou S6f.1 — Indonesian/English/Mixed STT evaluation

## Verified incoming run

S6f.0 passed **592/592 unit tests** on Windows and the real-world voice
run no longer showed the previous Windows Unicode `charmap` exception.
The `RequestsDependencyWarning` remains an independent package issue.

The run also showed that Whisper `auto` can detect `th` (Thai) or `ms`
(Malay) for utterances intended as English or Indonesian. One clear
example was the English sentence *I'm currently playing Hollow Knight*,
which was transcribed correctly despite a `th` detection with score 0.28.
That illustrates why language probabilities should **not** be conflated
with transcript accuracy.

## S6f.1 implementation

The existing **offline** benchmark now includes these diagnostics for
`auto` in addition to category-wise WER, CER and median STT time:

- `unsupported`: Whisper reported a language outside id/en
- `missing`: the language was absent
- `low-score(<0.45)`: heuristic for a weak detected-language score;
  **not** a measured probability that the words are correct
- `id/en mismatch`: an id or en labeled sample was detected as the
  other *supported* language; reported as a fraction of id/en samples
- `mixed/unscored`: mixed speech is not assigned a single ground-truth
  language label; score it using WER/CER instead

This makes label issues visible **without changing inference behavior**
or automatically selecting a new speech model.

## Collect repeatable and private audio

The existing raw console log records text only. **It cannot measure WER**
against the original audio without a separately recorded speech file and
ground-truth transcript. Do not interpret earlier `[Profile] Whisper
confidence` or auto language scores as WER.

Use Windows Voice Recorder or another local recording tool. Save each
utterance as `.wav` (preferred, 16-kHz mono if the recorder allows it),
or `.mp3/.m4a/.flac`. The benchmark validates the audio file path.
Record a fresh labeled sample set with approximately 4–6 recordings per
category (Indonesian, English, mixed); 3 is enough for an initial smoke
check, but not to select a production default.

Create the example manifest:

```powershell
python -m scripts.benchmark_stt_language --manifest .\tests\audio_manifest.local.json --init-manifest
```

It contains three example entries, but **does not record audio**.
Edit the JSON: filenames must point to existing audio files relative
to `tests/audio_manifest.local.json` and `reference` must be the
**exact words actually spoken**, not Whisper's output.

Illustrative entries (not claimed to be recorded):

```json
[
  {"audio": "id_01.wav", "reference": "Aku sedang belajar Python dan PostgreSQL.", "category": "id"},
  {"audio": "en_01.wav", "reference": "I'm currently playing Hollow Knight.", "category": "en"},
  {"audio": "mixed_01.wav", "reference": "Aku mau deploy Laravel app ke Railway.", "category": "mixed"}
]
```

Run the benchmark offline:

```powershell
python -m scripts.benchmark_stt_language --manifest .\tests\audio_manifest.local.json
```

Only summary metrics are printed by default. `--show-examples` reveals
recognised private transcripts; avoid it when sharing results. The script
runs fixed Indonesian, fixed English, and auto over the **same recordings**
with the same Whisper model and most settings; compare WER/CER by
category instead of only the pooled overall score.

## Windows tests for this branch

```powershell
git fetch origin
git switch feature/stt-bilingual-evaluation-s6f1
git pull origin feature/stt-bilingual-evaluation-s6f1
python -m unittest tests.test_stt_multilingual -v
python -m unittest discover -s tests -v
```

No default `SATOU_STT_LANGUAGE_MODE` or `SATOU_LANGUAGE` change is
proposed. Once real labeled audio results are available, compare
accuracy and runtime before testing alternative STT models or
specialised language policies.

## Remaining issues

- Spoken answers can still be long: a three-benefit Python request
  previously took 24+ seconds of spoken TTS. This is mainly duration
  of the generated speech; evaluate answer verbosity separately
- Requests dependency versions trigger a warning but do not block STT
- F7 remains terminal-only. Avatar/subtitles are deferred to the future
  visual-model milestone
