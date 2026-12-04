# Satou S6f.2 — Capture a larger labeled bilingual dataset

## Real Windows baseline (2026-11-10)

S6f.1 passed 15/15 targeted tests and **594/594 total unit tests**.
The existing three WAV samples produced these results:

| Mode | Overall WER | Overall CER | Median |
| --- | ---: | ---: | ---: |
| fixed_id | 29.4% | 27.9% | 2.00 s |
| fixed_en | 0.0% | 0.0% | 1.91 s |
| auto | 29.4% | 27.9% | 3.43 s |

There was only **one audio file each** for id/en/mixed. The English
sample's WER was 83.3% for fixed_id and auto, but 0% for fixed_en.
These are genuine measured results for those three local samples,
not enough evidence to change Satou's default language.

## New local capture utility

The new `scripts.record_stt_sample` records 16-kHz mono 16-bit PCM
WAV from the system default microphone. It writes a new WAV and appends
the **user-supplied**, exact reference string to the existing benchmark
manifest. It does not run Whisper, use Ollama, access cloud, or
automatically learn from the recording.

Run from the project root:

```powershell
git fetch origin
git switch feature/stt-benchmark-capture-s6f2
git pull origin feature/stt-benchmark-capture-s6f2

python -m unittest tests.test_stt_sample_recorder_s6f2 -v
python -m unittest discover -s tests -v
```

Your `tests/audio_manifest.local.json` already contains id_01,
en_01, and mixed_01. **Do not run --init-manifest again**.

Add one new recording by naming an unused WAV (for example):

```powershell
python -m scripts.record_stt_sample --manifest .\tests\audio_manifest.local.json --audio id_02.wav --category id --reference "Aku sedang belajar Python." --duration 5

python -m scripts.record_stt_sample --manifest .\tests\audio_manifest.local.json --audio en_02.wav --category en --reference "Can you explain how PostgreSQL works?" --duration 5

python -m scripts.record_stt_sample --manifest .\tests\audio_manifest.local.json --audio mixed_02.wav --category mixed --reference "Aku mau deploy Laravel ke Railway." --duration 5
```

The recorder begins immediately after the command starts: speak the
reference sentence clearly once. It records exactly 5 seconds by
default. Adjust `--duration` (1–20 seconds) to match actual speech.
**Never label a recording with words you did not actually say.**
Review a recording before considering it part of the benchmark,
and adjust the manifest reference manually if your utterance differed.

Important privacy note: the `--reference` argument appears in
PowerShell command history. Use generic sample phrases only; do not
put passwords, personal addresses, sensitive conversations, or API keys
in this dataset. Audio and the manifest remain on the local machine.
WAVs are covered by the repo `.gitignore` rule, but check your Git
status before ever committing a manifest.

Add about 4–6 further samples **per category** (different sentences),
preferably some with everyday speech and some with technical nouns.
Do not repeat exactly the same sentence as every sample, or the
corpus will overfit a tiny set of phrases.

Run the fair comparison:

```powershell
python -m scripts.benchmark_stt_language --manifest .\tests\audio_manifest.local.json
```

The output prints only aggregate WER/CER, latency, and auto-detection
diagnostic counts by default. No transcript text is shown unless you
explicitly enable `--show-examples`. Please share summary only.

## Limitations

- The recorder uses the default microphone; switch the Windows default
  input device if it selects the wrong one
- A manifest and WAV files are not a dataset until their references
  have been manually checked
- Sample collection and test timing are not blind or randomized
- The benchmark uses fixed-id, fixed-en, auto on identical audio.
  Do not change Satou runtime `SATOU_STT_LANGUAGE_MODE` until
  the larger sample set is reviewed
- Terminal F7 remains unchanged; subtitle/avatar integration is
  deferred to the visual model milestone
