# Satou v5.17-E5g-d3 — Ambiguous Entity Review + Same-Audio STT Benchmark

**Draft; stacked on E5g-d2b PR #49. Default OFF in live voice. Owner Windows acceptance pending.**

## Why

The owner validated E5g-d2b F7 reliability with **9/9** dedicated tests, prior **23/23** F7 tests, and **1,713** full-suite tests **OK (6 skipped)**. In the live voice trials, F7 text corrections were accepted on multiple turns; accidental/unintentional ESC was not established. STT recognition of uncommon names remains a separate concern: game **Arknights** was heard as `arknight`, **BlazBlue** as `Blas buk`/`Blas Blue`, **Hollow Knight** as `Hollow Night`; technical **PostgreSQL** as `post 3 SKL` in a database question. Avg logprob can look acceptable despite incorrect names. Prior prompt tests used DIFFERENT spoken takes and cannot establish causal accuracy improvement.

## 1. Conservative entity clarification (LIVE, opt-in)

```dotenv
SATOU_STT_ENTITY_REVIEW_ENABLED=false
```

When the flag and `SATOU_VOICE_CONFIRMATION=true` are both enabled, a few **known ambiguous string patterns from owner's observations** lead to existing F7/F8/F9/ESC transcript review. They never change the text themselves:

- A game title **possibly** transcribed as `arknight`, `Arc Knight`, `Art Knights`, `arkenai`, or `arcernay` when there is explicit game context
- A game title **possibly** transcribed as `Blas buk`, `Blas Blue` or `Blast Blue` with explicit game context
- `Hollow Night` appearing as a phrase, possibly meant as *Hollow Knight*
- `database post 3 SKL` or `database Post-Create SKL`, possibly meant as *PostgreSQL*

Unknown titles such as `ZELE` are **not** classified as errors merely for being unknown. A legitimate title that happens to match a near-miss can be accepted unchanged using F8. This is NOT universal unknown-entity recognition, voice-spelling recognition or model-led correction. No rewrite, auto lexicon learning, second speech decode, classifier, web/cloud call, new privilege or saved user audio.

**We must evaluate false confirmation frequency** before expanding the patterns or turning the flag ON by default. The optional rule is intentionally conservative. All other older E5g-d2 selective-review rules remain independent.

## 2. Offline paired benchmark, expressly started by owner

New command: `python -m satou.voice.stt_benchmark`. This is a **separate manual command**, not invoked by normal Satou voice conversation. It does not change any voice mode switches, user model routing, history, memory or the pending speech lexicon.

Default model is local `base` (or `SATOU_STT_MODEL`), CPU int8. Uses the same microphone waveform object for each prompt arm and exactly the same `language`, `beam_size`, VAD, and `condition_on_previous_text=False` settings as the existing voice transcriber. The ordinary voice **PCM normalization pass** is applied once to the recorded/read audio before benchmarking, with a too-quiet capture rejected before model initialization. Each arm is sequential and decoded independently; benchmark mode intentionally makes **2–3 STT passes** on the same prepared input and is **not** representative of one-turn live latency. No new Ollama inference.

**Recommended test: one manually authorized mic capture in RAM**

```powershell
python -m satou.voice.stt_benchmark --record-seconds 6 --topic games --terms "Arknights, BlazBlue" --reference "Apakah kamu tahu game Arknights?" --entity "Arknights"
```

The command prints a starting capture message, captures only the next 6 seconds, and uses the same captured signal in the baseline/topical/candidate prompt arms. No WAV/transcript file is created by this script. Both `--reference` and `--terms` are manually supplied and never added to the permanent vocabulary. Note: PowerShell command history may retain text supplied as command arguments; use public, nonprivate test sentences.

Other examples:

```powershell
# Change topic and expected title; new explicit capture
python -m satou.voice.stt_benchmark --record-seconds 6 --topic games --terms "BlazBlue, Arknights" --reference "Siapa pengembang seri game BlazBlue?" --entity "BlazBlue"

# Reuse one already-existing 16-kHz mono 16-bit PCM WAV, no new recording
python -m satou.voice.stt_benchmark --audio .\sample_stt.wav --topic games --terms "Hollow Knight, BlazBlue" --reference "Apakah kamu tahu game BlazBlue?" --entity "BlazBlue"

# Pure coding topic, two arms if no manual terms supplied
python -m satou.voice.stt_benchmark --record-seconds 6 --topic programming --reference "Bagaimana cara membuat database PostgreSQL?" --entity "PostgreSQL"
```

**Limits:** WAV input requires mono, 16kHz, signed 16-bit uncompressed PCM, duration about 0.33–15 seconds, regular non-symlink file, max ~484 KB. Explicit microphone capture duration is 1–15 seconds, RAM-only. Terms are at most six ASCII public terms of at most 40 characters each; base + candidate prompt max 240 chars. No term is inferred from what Whisper guessed or what Qwen generated.

The benchmark constructs `WhisperModel(..., local_files_only=True)`; it refuses to download weights. The selected model must already be cached and working locally. `--model small` is possible **only if small is already cached**; no automatic model retrieval is attempted. It does not silently switch to a cloud ASR provider.

**Output interpretation:**

- `Teks STT` — actual decoded text, which the owner can compare against what was truly spoken
- `WER leksikal` — normalized word edit distance vs **owner-provided expected transcript** (0 is exact lexical match); WER can exceed 1 and is NOT a truth/semantic accuracy score
- `Entitas cocok persis` — merely a literal string match to the owner-supplied title; it is NOT evidence that Whisper heard that title, and prompts can bias the decoder
- `Avg logprob` — NOT calibrated word/entity correctness
- `Waktu decode` — sequential per-arm time; first arm may include decoder warmup. Compare errors primarily, and use multiple benign sample recordings before interpreting timing

Only the runtime output is shown in terminal. The script does not save audio, transcriptions, prompts, or metrics; it does not permanently clear shell command history, Python process memory, third-party caches, or logs external to Satou.

## 3. Windows validation commands

```powershell
git fetch origin
git switch feature/v5-17-e5gd3-entity-review-stt-benchmark
python -m unittest discover -s tests -p "test_v517_e5gd3_entity_stt_benchmark.py" -v
python -m unittest discover -s tests -p "test_v517_e5gd2b_f7_console_reliability.py" -v
python -m unittest discover -s tests -v
```

**24 new offline tests authored**. Expected totals based on 1,713 owner-passed previous tests: 24 focused and ~1,737 total (approximately six skips). Owner Windows tests have NOT yet been reported, and there is no accuracy result yet.

**Optional live review test AFTER focused tests pass:**

```powershell
$env:SATOU_VOICE_CONFIRMATION="true"
$env:SATOU_VOICE_TYPED_CORRECTION_ENABLED="true"
$env:SATOU_VOICE_REVIEW_ALL="false"
$env:SATOU_STT_ENTITY_REVIEW_ENABLED="true"
$env:SATOU_VOICE_SPOKEN_CONFIRMATION="false"
python main.py --voice
```

Speak questions containing common correct titles and some previously difficult titles. If Whisper actually emits a near-miss cue, Satou should show the original unmodified text with F7/F8/F9/ESC. It should **not** do that for the normal `Halo!` or `game ZELE` just because the name is unfamiliar. It may still miss other unpredictable errors. Return `SATOU_STT_ENTITY_REVIEW_ENABLED=false` after the experiment if it introduces noisy confirmations.

## Acceptance gates

- [ ] 24 new tests and full regression pass on Windows; existing F7 behavior is stable
- [ ] Same-audio benchmark can run with owner-authorized single mic capture and an already-cached local Whisper model
- [ ] Baseline/topical/candidate arms get SAME waveform with SAME decoding settings
- [ ] No default extra inference in normal voice mode, no auto-save and no model download
- [ ] Optional entity gate holds only limited observed patterns for human review; never guesses canonical replacements
- [ ] Unknown valid names do not induce blanket confirmations or silent alias learning
- [ ] Do not claim improved STT word/entity accuracy from unit tests; review actual paired benchmark outcomes
- [ ] Remain Draft until owner explicitly approves a merge

## Next

After collecting several consented same-audio results, decide whether Base should remain default and whether curated hints warrant wider coverage. Keep **E5g-e Verified Speech Lexicon** separately approval-gated: a second explicit Save approval to persist verified heard->intended pairs, context scoping, deletion/rollback, and no auto-learning from model-generated answers.