# Satou v6 S5 — Multilingual STT Experiment

This is a **controlled experiment**, NOT a permanent change to the default
STT language. It builds on S2–S4 and keeps the existing voice controls intact.

## Switches (private .env)

```dotenv
SATOU_LANGUAGE=id
SATOU_STT_LANGUAGE_MODE=fixed
```

| Mode | Whisper argument | Behavior |
| ---- | ---------------- | -------- |
| `fixed` | `language="id"` | Existing Indonesian baseline (default) |
| `fixed` and `SATOU_LANGUAGE=en` | `language="en"` | English-only experimental comparison |
| `auto` | `language=None` | Whisper detects the language per recording |

`auto` does **not** continuously recognize language boundaries within a single
sentence; it may select the wrong language for short or mixed utterances.
S5 does not introduce a second STT model, translation, automatic retry,
new hardware requirements, or model-based autocorrection.

When `SATOU_PROFILE=true`, Satou prints the selected language (or the
detected language and its heuristic language detection score). That score
is *not* a measure of transcript accuracy.

**Rollback:** set `SATOU_STT_LANGUAGE_MODE=fixed` and
`SATOU_LANGUAGE=id`, then restart Satou.

## Test the branch

```powershell
git fetch origin
git switch feature/stt-multilingual-experiment-s5
git pull origin feature/stt-multilingual-experiment-s5
python -m unittest tests.test_stt_multilingual -v
python -m unittest discover -s tests -v
```

For a quick informal microphone test, record the same spoken phrases on
separate sessions (voice mode uses F9). Run once with `fixed`, once with
`auto`. This is **not** a scientifically controlled comparison because
each microphone take is different.

## Better: same-recording offline benchmark

Create a local test directory (ignored by Git; never commit voice data),
and record a minimum of ~30 audio clips: 10 Indonesian, 10 English, and
10 genuinely mixed; include vocabulary such as Arknights, Laravel,
Hollow Knight, Wuthering Waves, PostgreSQL.

Initialize a local manifest template first (this creates only JSON, not audio):

```powershell
python -m scripts.benchmark_stt_language --manifest data/stt_benchmark/manifest.json --init-manifest
```

Record audio files that match the manifest filenames, then replace each
placeholder reference with a *human-verified transcript of what was actually
spoken*. The default examples are only starter placeholders; no fake audio is
generated. For accurate scoring, record at least 10 clips per category.

Example `data/stt_benchmark/manifest.json`:

```json
[
  {"audio":"id_01.wav","reference":"Satou, buka Visual Studio Code.","category":"id"},
  {"audio":"en_01.wav","reference":"Explain the PostgreSQL database.","category":"en"},
  {"audio":"mixed_01.wav","reference":"Aku mau deploy Laravel ke Railway.","category":"mixed"}
]
```

Place matching audio files alongside the manifest, then run:

```powershell
python -m scripts.benchmark_stt_language --manifest data/stt_benchmark/manifest.json
```

The script loads the configured faster-whisper model **once** and runs
**three modes** on each **identical audio file**:

- `fixed_id`: force `language="id"`
- `fixed_en`: force `language="en"`
- `auto`: use `language=None` for Whisper detection

It uses the same beam size, prompt and S2 hotwords for each mode. These
benchmark modes do **not** change the `.env` voice configuration and do not
depend on the value of `SATOU_LANGUAGE`; the everyday Satou voice
mode still respects `SATOU_STT_LANGUAGE_MODE=fixed` and `SATOU_LANGUAGE=id`.
The three modes run sequentially (ID, EN, auto) so latency measurements can
be sensitive to warm caches / system load. Prefer multiple independent runs
and a larger labeled sample before comparing performance. It prints WER, CER, and median STT time
for each category plus an overall aggregate. It does not upload audio,
store inferred transcripts or call a cloud model. Detailed hypothesis
transcripts appear only with explicit `--show-examples`.

### Evaluation criteria

Do **not** choose a new default just because one clip transcribes perfectly.
Compare **all three language modes** across **all three sample categories**, and latency. Ideally run a
representative batch under both quiet/noisy conditions. Keep `fixed`
as the fallback unless accuracy improvements are reproducible and
mixed-language regressions are acceptable.

## Unchanged backlog

- S6 audio robustness, microphone and confidence gating
- F7 keyboard transcript editor
- Push-to-talk, toggle voice, toggle + "Halo Satou" wake word
- Better sentence-level code-switching routing (future research)
