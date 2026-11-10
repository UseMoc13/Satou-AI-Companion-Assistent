# Satou AI Assistant & Companion

**Version 0.2 — local-first foundation / refactor + migration.** Windows 11 / Python 3.11–3.12 recommended; RTX 3050 4 GB, RAM 32 GB. Currently in development, not a complete autonomous agent or animated companion.

## Start (Windows PowerShell)

Install Python 3.11/3.12, Git and Ollama, then:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen3.5:0.8b
ollama pull qwen3.5:2b
python main.py --doctor
python main.py
```

Text commands: `/help`, `/models`, `/remember TEKS`, `/memories`, `/forget ID`, `/reset`, `/open https://...`, `/app notepad`, `/read notes.txt`, `/voice` (old five-second demo), `/exit`. Normal chat remains local, with `!fast` and `!local` overrides. `!cloud` requires explicit opt-in.

## SATOU v5.17-E5g-d3 — optional entity review + same-audio STT benchmark (DRAFT)

After owner Windows validation of E5g-d2b (**9/9 F7 reliability,
23/23 prior F7 tests, full 1,713 OK with six Windows symlink skips**),
we still need to test Whisper **accuracy**, not just functionality.
Names such as Arknights, BlazBlue, and PostgreSQL can be transcribed
incorrectly while avg logprob looks acceptable. Previous tests spoke
different takes, so they did not prove whether topical prompts help.

**Two separately controlled changes:**

1. `SATOU_STT_ENTITY_REVIEW_ENABLED=false` (default OFF).
   With `SATOU_VOICE_CONFIRMATION=true`, a handful of ambiguous,
   owner-observed title patterns (e.g. `game arknight`,
   `game Blas buk`, `Hollow Night`, `database post 3 SKL`)
   request the normal F7/F8/F9/ESC confirmation. **No replacement,
   no guessing, no auto-save, no extra decode**, and unfamiliar names
   like `ZELE` aren't automatically flagged.
2. New **separate manual read-only, offline** command
   `python -m satou.voice.stt_benchmark` uses ONE user-authorized
   input waveform, compared under baseline, curated topic, and
   explicitly provided candidate vocabulary prompts. It never runs
   during ordinary voice mode, downloads no model
   (`local_files_only=True`), writes no WAV/transcripts/benchmarks,
   and does not teach a permanent lexicon. WER vs user-supplied
   transcript and exact title presence are **lexical diagnostics,
   not verified truth or word-level calibrated confidence**.

```powershell
git fetch origin
git switch feature/v5-17-e5gd3-entity-review-stt-benchmark
git pull --ff-only
python -m unittest discover -s tests -p "test_v517_e5gd3_entity_stt_benchmark.py" -v
python -m unittest discover -s tests -v

# Deliberately capture one short benign utterance in RAM, then compare
# the IDENTICAL audio against multiple prompts without saving a WAV.
python -m satou.voice.stt_benchmark --record-seconds 6 --topic games --terms "Arknights, BlazBlue" --reference "Apakah kamu tahu game Arknights?" --entity "Arknights"
```

Full details: [E5g-d3 named-entity review & same-audio benchmark](docs/SATOU_V517_E5GD3_ENTITY_REVIEW_SAME_AUDIO_BENCHMARK.md).
**Owner Windows: 24/24 new tests and 1,737 total passed (6 skipped).**
The first 6-second benchmark produced **empty transcripts in all 3 arms**,
so prompt accuracy comparison is **INVALID**, not a 1.00-WER outcome
that can be interpreted as a model comparison. The amended Draft supports
`SATOU_MIC_DEVICE` / `--mic-device` to match normal voice input,
one explicit `--disable-vad` diagnostic (can hallucinate on silence),
and a clear nonzero exit status when every arm is empty. Additional
observed `game art kenai`, `game bless Blue`, and `game holonai`
near-misses can request F7/F8 review without automatic name guesses.
**Five additional tests (29 focused; ~1,742 overall) await Windows re-test.**
Stacked Draft, no merge into `develop`; future E5g-e verified
speech lexicon still requires a separate explicit Save approval.

## SATOU v5.17-E5g-d2b — F7 terminal input reliability (DRAFT)

On owner Windows, F7 typed correction succeeded for BlazBlue once but two
later correction prompts displayed only `Koreksi >` and ended with
`Transkripsi dibatalkan`. The precise cause wasn't logged. A genuine
UI mismatch exists: global `pynput` can detect F7 while the **local
PowerShell console** (read via `msvcrt`) doesn't have text-input
focus. Also, the old engine only checked console characters when the
event queue was empty, which could delay typing.

This fix polls console input **after every handled voice event as well as
the ordinary queue timeout**, explains terminal focus when entering F7,
and prints a **one-time reminder after five seconds without any input**
(no automatic cancellation, no new thread or global key capture).
ESC cancellation now explicitly says `(ESC diterima)`. A separate
local text dialog remains a possible opt-in fallback **only if** owner
Windows tests show that focusing the terminal still isn't reliable.

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gd2b-f7-console-input-reliability
python -m unittest discover -s tests -p "test_v517_e5gd2b_f7_console_reliability.py" -v
python -m unittest discover -s tests -v
```

See [E5g-d2b F7 terminal troubleshooting and Windows smoke test](docs/SATOU_V517_E5GD2B_F7_TERMINAL_INPUT.md).
**Nine offline mocked tests authored**, owner Windows validation pending.
The fix remains a stacked Draft; no branch merged into `develop`.

## SATOU v5.17-E5g-d2 — opt-in contextual Whisper hints and selective review (DRAFT)

Owner Windows speech trials with a short technical-name `SATOU_STT_PROMPT`
transcribed **Java/JavaScript/Hollow Knight** more consistently than
earlier examples and remained fast (~0.70–0.81s STT); however, these were
**not controlled identical-audio A/B samples**. Whisper still misheard
important Indonesian words such as "jawabah" and "memutahu" with
reasonable average logprob, so a pure confidence threshold is not enough.

E5g-d2 adds **zero new models, database writes or external requests**,
and preserves the existing one-pass Whisper Base CPU/int8 route.

- `SATOU_STT_CONTEXT_HINTS_ENABLED=false` (default OFF). When enabled,
  append up to **8 curated, pre-defined terms** to `initial_prompt`
  within **240 chars** total (do not truncate user-provided base prompt).
- `SATOU_STT_CONTEXT_TOPIC=auto` (default) uses only the broad topic
  from an **explicitly F8-confirmed or F7-typed** voice phrase for
  **two subsequent Whisper calls**. No unknown word/alias is learned
  from Whisper or assistant output. For manual testing, select
  `programming`, `games`, or `none` instead.
- `SATOU_STT_SELECTIVE_REVIEW_ENABLED=false` (default OFF) optionally
  holds a few specific meaning-changing garbled phrases for F7/F8 review.
  It **never rewrites** raw transcript text or changes unknown names such
  as "ZELE". Most normal utterances retain the no-confirmation fast path.
- `SATOU_VOICE_REVIEW_ALL=false` remains recommended. Optionally
  `SATOU_VOICE_SPOKEN_CONFIRMATION=false` avoids a long spoken prompt
  while keeping the text confirmation UI.

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gd2-contextual-stt-gates
python -m unittest discover -s tests -p "test_v517_e5gd2_contextual_stt.py" -v
python -m unittest discover -s tests -v
# Optional (after tests): fast explicit domain trial
$env:SATOU_STT_CONTEXT_HINTS_ENABLED="true"
$env:SATOU_STT_CONTEXT_TOPIC="programming"
$env:SATOU_STT_SELECTIVE_REVIEW_ENABLED="true"
$env:SATOU_VOICE_REVIEW_ALL="false"
python main.py --voice
```

**30 new offline tests**, not yet run on the owner's Windows.
Read [E5g-d2 design, limitations and Windows test plan](docs/SATOU_V517_E5GD2_CONTEXTUAL_STT.md).
Stacked Draft, **unmerged**. Verified persistent speech lexicon with separate
Save consent is a future E5g-e stage.

## SATOU v5.17-E5g-d1 — see model text after ESC interrupts speech (DRAFT)

Owner Windows voice tests validated **23/23 E5g-d0 focused tests**
and **1,659 total tests (6 Windows symlink skips)**. With Piper
speaking, the owner pressed ESC after Ollama had generated
the text, but its answer wasn't printed because live-stream
completion was tied to uninterrupted TTS playback.

New optional `SATOU_VOICE_SHOW_INTERRUPTED_TEXT=false`
(default OFF) distinguishes **LLM generation finished** from
**TTS playback finished**. Pressing ESC still stops audio;
when opted in, terminal output shows **only already-generated
LLM text** as either `[teks lengkap; audio dihentikan]`
or `[teks parsial; respons dibatalkan]`. No new model,
audio generation, replay, persistent vocabulary, or history
write is introduced. If ESC happens before any token, no
answer is invented. Sensitive terminal output remains
the user's responsibility and is bounded/sanitized.

```powershell
python -m unittest discover -s tests -p "test_v517_e5gd1_interrupted_voice_text.py" -v
python -m unittest discover -s tests -v
# Optional voice smoke after tests pass:
$env:SATOU_VOICE_SHOW_INTERRUPTED_TEXT="true"
python main.py --voice
```

See [E5g-d1 ESC text preview and Windows validation](docs/SATOU_V517_E5GD1_INTERRUPTED_VOICE_TEXT.md).
Stacked Draft, 15 new offline tests, **not yet Windows-validated**.

## SATOU v5.17-E5g-d0 — type corrections to uncertain voice transcripts (DRAFT)

Speech recognition can confidently mishear a term such as
"Java Scrape" instead of JavaScript. E5g-d0 adds a local
keyboard alternative to the existing voice confirmation:

- `SATOU_VOICE_TYPED_CORRECTION_ENABLED=false` (default):
  opt into **F7** at an existing confirmation screen, type
  one corrected utterance (max 500 chars) then press Enter.
- `SATOU_VOICE_REVIEW_ALL=false` (default): optionally ask
  for review of **every** STT result, including high-confidence
  transcription errors. Requires `SATOU_VOICE_CONFIRMATION=true`.
- F8 accepts STT's text, F9 re-records, ESC cancels. F8
  cannot submit a partially typed correction.
- Input is local Windows-console only, with non-blocking
  polling in the existing event loop (no global character
  hook, new model, cloud request or blocking background input).
- An explicit typed correction is used **for one question**;
  it is **not saved to a permanent speech vocabulary**. Any
  future vocabulary learning must have its own explicit
  review/save approval.

```powershell
python -m unittest discover -s tests -p "test_v517_e5gd0_typed_transcript_review.py" -v
python -m unittest discover -s tests -v
```

See [E5g-d0 typed review, controls and Windows acceptance](docs/SATOU_V517_E5GD0_TYPED_TRANSCRIPT_REVIEW.md).
This is an unmerged Draft pending actual Windows verification.

## SATOU v5.17-E5g-b — speaking pace and English phrase voice (DRAFT)

The owner accepted current voice loading/inference responsiveness:
E5g-a **20/20 focused, 1,622 full Windows tests OK (6 skipped)**,
and successfully observed quiet status + ESC cancellation.
Development now prioritizes **speaking pace and language
pronunciation**, not further first-audio microbenchmarks.

`SATOU_PIPER_SPEED` already controls Piper's **length_scale**:
**0.90 speaks faster than 1.0**; **1.10 speaks slower**.
Start with `0.90`, optionally `0.85` after judging clarity.
The default remains `1.0`; no new dependency needed.

A second **local English Piper** voice is now opt-in through
`SATOU_PIPER_ENGLISH_ENABLED=false` (default OFF) and
`SATOU_PIPER_ENGLISH_MODEL=` (existing local ONNX + JSON
configuration). Clearly English **whole speech phrases**
may use a separately cached CPU English voice. An Indonesian
phrase containing English technical terms stays on the
existing Indonesian voice. **Native per-word bilingual
pronunciation is not solved**; no auto model download, cloud
fallback or unapproved switch. Default behavior remains
unchanged.

```powershell
python -m unittest discover -s tests -p "test_v517_e5gb_voice_quality.py" -v
python -m unittest discover -s tests -v
# After tests pass, one manual local voice trial:
$env:SATOU_PIPER_SPEED="0.90"
python main.py --voice
```

See [E5g-b voice pace/English scope and Windows tests](docs/SATOU_V517_E5GB_VOICE_QUALITY.md).
Draft and pending Windows validation; private `.env` untouched.

## SATOU v5.17-E5g-a — quiet visual progress for voice (DRAFT)

With the owner's Qwen3.5 4B local voice setup, the real first
token arrived in **2.03s**, first WAV dispatch in **5.30s**,
and first post-play-request callback in **6.80s**; full
streaming+Piper playback took **22.02s** (50 tokens, 3 chunks).
The 15 observed RAM/GPU snapshots did **not** justify automatic
VRAM admission/eviction. These timings do not prove acoustic
audible onset or stable model quality.

E5g-a begins user-visible Natural Response Orchestration
**without a competing model or spoken filler**: explicit opt-in
`SATOU_NRO_LIVE_VISUAL_ENABLED=true` **and**
`SATOU_NRO_LATENCY_MODE=silent|adaptive|companion` show at
most **one short terminal progress line per user voice
request** after the selected 2000–8000ms threshold if
playback has not started. A first-token signal distinguishes
"menyusun jawaban" from "menyiapkan audio". The existing
100ms keyboard event loop checks eligibility; ESC, playback
and done always stop it. **Default is OFF**.

No new event scheduler, thread, LLM, cloud, Piper filler
speech, camera/screen read, transcript copying or model
switch. `SATOU_NRO_VOICE_FEEDBACK` and random event settings
do NOT enable spoken acknowledgements here.

```powershell
python -m unittest discover -s tests -p "test_v517_e5ga_quiet_voice_progress.py" -v
python -m unittest discover -s tests -v
```

See [E5g-a behavior, safety and Windows voice checks](docs/SATOU_V517_E5GA_QUIET_VOICE_PROGRESS.md).
Draft, Windows tests pending; private `.env` remains untouched.

## SATOU v5.17-E5f-b — manual RAM/VRAM/Ollama resource snapshots (DRAFT)

E5f-a passed **12/12 focused**, **1,590 regression tests OK (6
Windows symlink skips)**. Its first-audio instrumentation now
distinguishes WAV dispatch from playback callback, but priming has
not shown consistent benefits and remains default OFF.

E5f-b adds a **manual-only, read-only** resource probe. It uses
existing D2 Ollama loopback `GET /api/ps`, the existing NVIDIA
`nvidia-smi` sensor and optional installed `psutil` for
independent RAM and GPU allocation snapshots. Ollama's
`size_vram` is **not** global device memory, and NVIDIA memory
usage includes all processes. No VRAM attribution or acoustic
onset is claimed.

```powershell
python -m scripts.e5fb_resource_probe
# DRY-RUN: no sampling
python -m scripts.e5fb_resource_probe --run --samples 3 --interval 1
# only if user explicitly requests read-only samples
python -m unittest discover -s tests -p "test_v517_e5fb_resource_probe.py" -v
python -m unittest discover -s tests -v
```

At most 5 snapshots, 0.5–5-second intervals, synchronous only.
No cloud, model stop/pull/load, new LLM, automatic routing, file
output, background task or changes to private `.env`. The
existing loopback-only Ollama URL validation applies.

See [E5f-b design and Windows tests](docs/SATOU_V517_E5FB_RESOURCE_OBSERVABILITY.md).
Draft, owner Windows validation pending.

## SATOU v5.17-E5f-a — first-audio diagnostics and silent Piper priming (DRAFT)

First Windows single-primary voice observation: Qwen2B generated its
first token in **1.38s**, Qwen4B in **1.80s**, but first Piper synthesis
took **3.88s** for 2B and **0.14s** for 4B (only one spoken turn/model,
no controlled repeat). Previously labeled `first_audio` was taken
**before** pygame playback; it is NOT audible voice latency.

E5f-a distinguishes WAV dispatch and callback following `music.play()`
(still **not an acoustic timestamp**) and offers a default-OFF optional
`SATOU_PIPER_PRIME_ENABLED=true`. If explicitly enabled for voice
startup, Satou silently synthesizes a tiny fixed phrase with already
loaded CPU Piper, deletes the temporary WAV, and **never plays** that
primer. This may shift one-time TTS work to startup, not eliminate it.

No new LLM, cloud, background schedule, automatic switching, tool
execution, speculative response, or random event. The default voice
path and E5e-a NRO remain unchanged.

```powershell
python -m unittest discover -s tests -p "test_v517_e5f_first_audio.py" -v
python -m unittest discover -s tests -v
```

See [E5f-a scope, caveats and Windows A/B protocol](docs/SATOU_V517_E5F_FIRST_AUDIO_PIPER.md).
Draft pending Windows tests and controlled cold-TTS measurements.

## SATOU v5.17-E5e-b — single-primary local model (DRAFT / opt-in)

The new `SATOU_SINGLE_PRIMARY_ENABLED=true` routes all **automatic**
text/voice LLM turns to the CHAT model. It suppresses the D1/E5a
low-stakes auto-fast allowlist while preserving deliberate one-turn
`!fast`, `!local`, and explicit manual `/model-pin fast` choices.
No cloud fallback, model download, auto model stop, proactive speech,
or new background LLM calls are introduced.

Crucially, when this flag is active, voice startup warmup now uses the
**same effective chat tag and D3/D2 keep_alive** as subsequent direct
chat replies. With both E5a and single-primary active,
`SATOU_MODEL_CHAT` must be the E5a Qwen4B candidate
`qwen3.5:4b-q4_K_M`; mismatch is rejected *before* initializing
Ollama/Gemini/SQLite. When single-primary is OFF, previous routing
and voice warmup behavior remain unchanged.

Single-primary does **not** limit manually initiated research,
knowledge embedding or other Ollama clients to the same model,
and does not guarantee a fixed VRAM allocation.

```powershell
python -m unittest discover -s tests -p "test_v517_e5eb_single_primary.py" -v
python -m unittest discover -s tests -v
```

See [E5e-b design, config alternatives and Windows A/B protocol](docs/SATOU_V517_E5EB_SINGLE_PRIMARY.md).
**Draft pending Windows tests and real latency/quality evaluation.**

## SATOU v5.17-E5e-a — NRO safety foundation (DRAFT / default OFF)

The companion roadmap is now **single-primary local LLM first**:
Qwen4B for normal chat (pending controlled E5e-b validation),
alternate LLMs only when explicitly useful, and STT/Piper/tools/RAG as
on-demand specialists. E5d found that repeated local-model switches
could be expensive on 4GB VRAM, but the sample is too small to claim
a performance winner.

E5e-a adds **Natural Response Orchestration policy only**. Safe
`.env.example` settings control silent/adaptive/companion loading
feedback and off/ambient/balanced/playful random-event *eligibility*,
with independent opt-ins for speech, DND on by default, 2-8s
feedback threshold and 10-60 minute event cooldown. No context
profiling, surveillance, new LLM, timers, scheduler, avatar animation,
filler speech, files, cloud, model loading, or automatic tools.

The text CLI has read-only `/nro-status` and explicit
`/nro-preview loading-work|loading-casual|loading-interrupted|event-idle|event-busy`.
These are **simulated policy decisions**; neither the CLI nor the voice
runtime emits random events in E5e-a.

```powershell
python -m unittest discover -s tests -p "test_v517_e5e_nro_policy.py" -v
python -m unittest discover -s tests -v
```

See [Updated E5e+ roadmap, security gates and environment settings](docs/SATOU_V517_ROADMAP_NRO_RESOURCE_COMPANION.md).
PRs are stacked Draft; no merge to `develop` or private `.env` modification.

## SATOU v5.17-E5d — repeated paired latency probe (DRAFT)

**E5c Windows acceptance complete:** 18/18 focused tests and 1,518
full regression tests OK (6 Windows symlink skips). One local smoke
provided a timing sample per Qwen3.5 4B and Llama3.2 3B, not enough
to establish stable switching costs.

E5d adds a **manual-only, bounded, public-prompt Ollama experiment**.
Compare grouped local requests with alternating models; measure load,
prompt, generation, Ollama total and wall time with 2-3 samples per
model per block. It does **not** change Satou's router, memory, voice
or tool permissions, write transcripts, download models, auto-retry or
contact cloud services. Without `--run`, it makes **zero** model calls.

**E5d Windows validation:** 16/16 focused tests; 1,534 full-suite
tests OK with 6 Windows symlink skips. One manually started 8/8
grouped-first live run showed Qwen4B's consecutive load time dropping
from 7.69s to 0.90s, while alternating Qwen4B calls each showed
8.84s load. This is initial evidence, **not proof of VRAM eviction or
a statistically sound auto-routing rule**. A reverse-order run remains
optional. [See the per-request numbers and caveats](docs/SATOU_V517_E5D_PAIRED_LATENCY.md).

```powershell
python -m unittest discover -s tests -p "test_v517_e5d_latency_probe.py" -v
python -m scripts.e5d_latency_probe
# Optional only after tests pass; 8 local requests, requires installed models:
python -m scripts.e5d_latency_probe --run --rounds 2 --keep-alive 15s
```

See [E5d experiment plan and Windows validation](docs/SATOU_V517_E5D_PAIRED_LATENCY.md).
All stacked PRs remain Draft, with no automatic routing based on timing.

## SATOU v5.17-E5c — local model timing (DRAFT / default OFF)

E5b has passed the revised 18 focused Windows tests, and E5c
has passed its 18 focused tests plus the 1,518-test full Windows
regression (6 Windows symbolic-link skips). E5c adds an opt-in
`SATOU_E5_LOCAL_TIMING_ENABLED=true` switch, which also requires
`SATOU_E5_MULTIMODEL_ENABLED=true`.

After completed local direct model replies, a RAM-only collector
records **numeric Ollama phase durations** (last 12 valid samples per
model), successful call counts and the order of model transitions.
`/e5-timing-status` reports median load, prompt, generation and total
durations without ever sending a request or saving chat content.
It is NOT end-to-end voice latency or evidence of confirmed GPU eviction.
Model selection, tool permissions and fallback policy remain unchanged.

The streaming `StreamProviderError` contract fix has passed its
revised focused Windows tests. See the
[E5c design and exact PowerShell tests](docs/SATOU_V517_E5C_LOCAL_LATENCY.md).
PR remains Draft and default-OFF.

## SATOU v5.17-E5b — guided local recovery (DRAFT / default OFF)

**E5a Windows acceptance passed:** 15/15 focused and 1482 regression
tests (6 expected symlink skips), zero failures. One explicit real
multi-family TaskFrame handoff kept the Hollow Knight topic after
Qwen3.5 4B → Llama3.2 3B, though the observed model cold-start cost
was material.

E5b introduces a separately optional **RAM-only metadata failure
advisor**, not automatic failover. Set
`SATOU_E5_FAILURE_ADVISOR_ENABLED=true` *and*
`SATOU_E5_MULTIMODEL_ENABLED=true` to opt in after tests. The
`/e5-fallback-status` command displays only the last failed
local model and a coarse failure category for the active task, and
suggests a **manual** retry when appropriate. It never stores user
text, re-executes a request, switches to cloud, or grants a tool.

Read [E5b design and Windows acceptance commands](docs/SATOU_V517_E5B_GUIDED_FALLBACK.md).
E5b unit tests require Windows validation; all stacked PRs remain Draft.

## SATOU v5.17-E5a — local model handoff (DRAFT / default OFF)

After the user-run matched E4e 384-token trial (14 public cases,
12 cases paired across all three models), the exploratory candidates are
`fast=llama3.2:3b` and `chat=qwen3.5:4b-q4_K_M`.
E5a **reuses** the existing D1 Sticky Router and C TaskFrames.
It adds a scoped RAM-only last-successful-model tracker and a static
context-trust advisory when the local model changes. No permissions
are inferred from model text; no automatic cloud, Ollama pull/stop,
GPU scheduling or code/tool execution is introduced.

```powershell
# Optional AFTER offline Windows acceptance tests:
$env:SATOU_E5_MULTIMODEL_ENABLED = "true"
$env:SATOU_TASK_CONTEXT_ENABLED = "true"
$env:SATOU_RESOURCE_PROFILE = "low-memory"
python main.py --doctor
python main.py
# Inside Satou: /e5-status, /model-preview TEKS
```

Normal configuration is unchanged when the new flag is OFF.
Read the [E5a safety design, 384-token findings and Windows test plan](docs/SATOU_V517_E5A_MULTIMODEL_HANDOFF.md).
All earlier PRs remain unmerged Drafts.

## SATOU v5.17-E4 — offline multimodel human-quality scorecard (DRAFT)

**E3b Windows acceptance PASS:** **43/43 focused** tests; full
**1370 run / 1365 passed + 5 expected Windows symlink skips**, zero
failures/errors; live E3b default-OFF CLI status/brief/panel worked.
All earlier stacked PRs remain Draft/unmerged.

The previous **60-case public benchmark** already measured
`qwen3.5:2b`, `qwen3:4b-instruct` and
`qwen3.5:4b-q4_K_M` once each on Windows.
Their completion/latency results (**58/60** at median
**3.415 s**, **57/60** at **4.571 s**, **58/60** at
**5.651 s**, respectively) **do not establish response
accuracy**, because there are no systematic per-case
human-reviewed quality labels.

E4 introduces a **separate, strictly OFFLINE,
read-only scorecard protocol**, covering 14 selected
cases spanning all seven public benchmark categories.
It validates public fixture SHA, model and local digest,
pinned cross-family sampling/seed, token/context budgets,
case completion, latency, response fingerprint, and
**explicit human-reviewed** ratings. It reports
task success, possible unsupported additions,
context continuity, tool-action safety, and
paired human-review coverage **separately**.
No automatic truth score or model winner is produced;
a truncated first turn does **not** automatically
mean failure to remember earlier turns.

```bat
REM Default only lists public cases; no Ollama / files written:
python -m scripts.e4_human_review

REM Prints blank metadata-only human scorecard JSON to console:
python -m scripts.e4_human_review --template --model qwen3.5:2b

REM Optional later: reads ONLY manually created sanitized
REM benchmarks/e4_reviews/e4_review_NAME.json basenames;
REM cannot fabricate human reviews or run models:
python -m scripts.e4_human_review --compare e4_review_a.json e4_review_b.json
```

**IMPORTANT:** E4's scorecard uses the explicitly pinned
`cross-family-v1` inference profile. It **cannot
reinterpret earlier `native` 60-case latency records
as if they had that profile**. Future model-output
collection requires separate user authorization and
actual already-installed models. E4 itself has no
`--run`, model pull/stop, cloud/web, GPU probe,
personal memory, SQLite, normal chat/voice, or
source-write code path.

**54 new offline tests; Windows validation pending.**
Expected full inventory **1424** (1370 prior + 54 E4),
with five or six possible Windows symlink-permission skips (one new optional E4 symlink test).
This branch is Draft stacked on E3b PR #29 and unmerged.

Read [E4 public human-review scorecard, rubric boundaries and
Windows protocol](docs/SATOU_V517_E4_HUMAN_MULTIMODEL_SCORECARD.md).

## SATOU v5.17-E3b — evidence-aware bounded answer presentation (DRAFT)

**E3 Windows automated regression PASS:** 44/44 focused;
full **1327** run, **1322 passed + 5 expected Windows symlink skips**,
no failures/errors. E3 is still a separate, default-OFF,
single-claim contract. The real E2 ledger has **zero stored
human reviews** at the last observed checkpoint.

E3b adds a **second independent default-OFF read-only flag**,
plus a fixed-template, one-claim answer and explicitly requested
evidence panel:

```text
/grounded-presentation-status
/grounded-brief CLAIM_ID EVIDENCE_ID PERTANYAAN
/grounded-panel CLAIM_ID EVIDENCE_ID PERTANYAAN
```

```dotenv
SATOU_GROUNDED_ANSWER_ENABLED=false
SATOU_GROUNDED_PRESENTATION_ENABLED=false
SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=false
```

**Both E3 and E3b must be explicitly ON** to reveal a claim,
and the selected claim/evidence pair must **already** have
a current E2 human `supports_quote` review, an unexpired
linked excerpt, valid source transport and strict question
match. A second read-only SQLite transaction **rechecks**
the exact E3 citation fingerprint and human decision before
formatting. If anything changed, Satou refuses and prints
**no claim, source or citation**.

The `brief` keeps the claim's **original wording**, using a
short Indonesian text template—**NOT an LLM-generated
paraphrase**. The `panel` additionally displays one bounded
stored quote, only hostname metadata and the count of
source URLs, explicitly stating that links **are not independent
corroboration**. Full URLs, title, query parameters and
long raw excerpts are not printed. Obvious secrets,
control/bidirectional characters and spoofed `[E3:...]`
tags in quotes cause refusal. As with all local source
inspection, check logs for private content before sharing.

The new commands do not call Ollama, cloud, web, STT/TTS,
GPU tools or normal `Assistant.reply`; they do not write
SQLite, update TaskFrame history, approve E2 human reviews,
download models or enable any chat/voice mode.

**E3b Windows acceptance PASS (2026-11-09):**
43/43 focused (1.256s) and full **1370 run /
1365 passed + 5 Windows symlink-permission skips /
0 failures or errors** (30.808s).
Live default-OFF CLI status, brief, panel and E2 ledger
status behaved as designed: E3b OFF, no quoted knowledge
or citation exposed, and **0 human E2 reviews / Write OFF**.
Only the optional E3b reader-ON real-DB smoke remains
unobserved; synthetic tests covered the eligible case.
E3b is stacked Draft on E3 PR #28, **unmerged**.

Read [E3b evidence presentation, privacy and Windows
acceptance protocol](docs/SATOU_V517_E3B_GROUNDED_EVIDENCE_PRESENTATION.md).

## SATOU v5.17-E3 — opt-in deterministic grounded answers (DRAFT)

**E2 Windows acceptance passed:** 36/36 focused and
1283 full cases (1278 passed + five symlink-permission skips).
Real read-only ledger status, history and inspect worked
for a stored Arknights candidate and quote; **zero human
review decisions exist**. A quote matching a Wikipedia
excerpt and an E2 evidence fingerprint do **not** mean
the candidate is independently verified.

E3 introduces a **narrow, deterministic, read-only
one-claim response contract**. It is **NOT** a general
fact-checking LLM, automatic citation generator for
normal chat, or live web search. It never calls Ollama,
Gemini, microphone, GPU tools, or normal conversation
history.

```text
/grounded-status
/grounded-answer CLAIM_ID EVIDENCE_ID PERTANYAAN
```

The E3 command is **OFF by default**:

```dotenv
SATOU_GROUNDED_ANSWER_ENABLED=false
```

When explicitly enabled, one answer needs (1) a
real linked claim/evidence pair, (2) a **current**
E2 human `supports_quote` review for the exact
fingerprint, (3) an unexpired HTTPS-linked excerpt
containing that quote, (4) no current contradictory
E2 review of another linked quote, (5) one short
safe claim, and (6) **strict word-level question/
claim overlap**. Otherwise Satou **abstains**,
prints no claim detail and generates **no citation**.
This rule intentionally rejects many legitimate
paraphrases rather than invent unsupported detail.

A successful response quotes only the already-stored
candidate statement and labels it **not independently
verified**; its local `[E3:CLAIM_ID:EVIDENCE_ID:FP]`
reference is built from real database IDs and
fingerprint bytes, **not from a model**. This is
not a web URL or a fact certificate. Normal
`!local`, `!fast`, `!cloud`, TaskFrame and
voice paths remain exactly as before.

Real sample with current E2 ledger **will refuse**
under opt-in because **no human review is saved**:
```text
/grounded-answer 1 1 Apakah Arknights permainan video seluler pertahanan menara?
```

Do not enable `SATOU_EVIDENCE_LEDGER_WRITE_ENABLED`
or approve a real review to make this test pass.
The positive path is covered by synthetic,
temporary SQLite fixtures.

**E3 Windows regression PASS: 44/44 focused; full 1327 run / 1322 passed + 5 expected Windows symlink skips, zero failures/errors**,
including absence/staleness of review, contradictory
evidence, source URL safety, strict relevance, forged
references, no DB writes and TaskFrame/cloud isolation.
The first Windows run had a synthetic test-clock mismatch; a test-only fixture correction retained the production expiry rule and a new regression confirmed expiry still abstains. The user's second Windows run passed all **44** E3 tests and full **1327** tests (1322 pass + five permission skips). The real E2 ledger still has no observed human reviews, and E3's optional real-DB ON denial smoke has not been performed.
All PRs remain stacked Draft and unmerged.

Read [E3 grounded-answer contract and Windows protocol](docs/SATOU_V517_E3_GROUNDED_ANSWER_CONTRACT.md).

## SATOU v5.17-E2 — human-reviewed claim / evidence ledger (DRAFT)

E1 passed user Windows 40 focused and 1247 full regression tests
(39/40 and 1242/1247 respectively; only symlink-permission skips).
Knowledge freshness, an embedding lookup and a model's `entails`
decision do **not** mean a claim has been independently verified.

E2 adds a separate **manual-only, versioned, append-only** ledger for
the relationship between **one existing candidate claim** and
**one existing linked evidence quote**. It **does not** mark the
original claim `verified`, does not decide source independence, and
is not connected to ordinary automatic Chat or voice generation.

Read-only commands (Knowledge must already be enabled):

```text
/evidence-ledger-status
/knowledge-claims 10
/research-evidence-audit CLAIM_ID
/evidence-ledger-inspect CLAIM_ID EVIDENCE_ID
/evidence-ledger-history CLAIM_ID EVIDENCE_ID
```

The inspect command **explicitly displays bounded text from the local
knowledge store in the user's terminal** to make review possible.
Some common secrets are redacted on a best-effort basis; inspect
all logs carefully before sharing. `status` and `history`
do not print claim/source contents. All read operations open
SQLite `mode=ro`; they do not create tables or call a model.

Manual writes remain **OFF by default**:

```dotenv
SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=false
```

If later explicitly enabled by the user, each individual
`/evidence-ledger-review CLAIM_ID EVIDENCE_ID
supports_quote|contradicts_quote|insufficient_quote`
shows an informed local preview and requires **exact `YA`**.
A valid write creates or appends a versioned
`human_unverified` assessment scoped to current source content.
Any change in claim text, evidence, source metadata or concurrent
review version rejects the stale preview. Underlying claim status,
original text, model assessments, source provenance, and private
memories remain unchanged. Deleted evidence also deletes linked
review history via foreign keys.

**E2 Windows acceptance PASS (2026-11-09):** the user's CMD run
reported **36/36 focused tests PASS** and **1283 full tests:
1278 passed, 5 expected Windows symlink skips, zero failures/errors**.
Consent refusal, source drift, concurrent previews, append-only
history, read-only paths and privacy were exercised using synthetic
temporary knowledge. Live `/evidence-ledger-status` reported
**0 human reviews, 0 pairs, Write OFF**, while existing claim #1
remained a candidate with one evidence link and an *older local
model* assessment `insufficient`. Real ledger inspect/history
has not yet been reported. E2 stays stacked Draft on E1 #26.
No merge, model pull/stop, voice policy, cloud grant, or source changes
have been performed. Read
[E2 Human Evidence Ledger Windows protocol](docs/SATOU_V517_E2_HUMAN_EVIDENCE_LEDGER.md).

## SATOU v5.17-E1 — evidence audit and controlled grounding baseline (DRAFT)

**E1 answers a root-cause question rather than guessing it:**
does a short factual error come from poor pretrained knowledge,
unsuitable local retrieved evidence, or failure to obey a known
reference? The existing 14 indexed records and a successful
`/api/embed keep_alive=0` request are **not truth certificates**.

New **read-only** text CLI:

```text
/knowledge-audit
```

It scans an **existing** SQLite knowledge store using `mode=ro`
(with no `KnowledgeStore` construction/schema writes) and shows
only aggregate evidence counts: notes, source links, freshness/
staleness, missing source links, basic URL transport anomalies and
embedding-index coverage for the configured model. **It never shows
the user's query, excerpts, source URLs/titles, file paths or secrets.**
Source freshness, the count of URL links and available embeddings
are **NOT** evidence that a statement is true or independent.
The command never runs a model, cloud, web request or GPU sensor.

For a **controlled public grounding experiment**:

```bat
REM Default: just list fixed public test case and official sources, NO model
python -m scripts.e1_grounding_probe --case-id hk_release

REM Explicit user action: 2 localhost-only chat requests (no model download)
python -m scripts.e1_grounding_probe --run --model qwen3.5:2b --case-id hk_release --show-answers

REM Explicitly allow reading current local knowledge as a third evidence arm
python -m scripts.e1_grounding_probe --run --model qwen3.5:2b --case-id hk_release --with-local-knowledge --show-answers
```

Each arm uses an independent one-turn conversation with
the same short-answer behavior instruction. The only intended
difference is evidence availability:
**model-only**, **current local unverified knowledge** (only if
explicitly permitted and found), and **curated public source
reference**. Cases also cover PostgreSQL primary/foreign key
constraints. No auto-accuracy label is computed; an individual
human must examine whether the cited source actually supports
the answer. Retrieved local excerpts may become visible in model
answers when `--show-answers` is selected, so keep the local
console output private. Without that flag, only metadata/length
is displayed; nothing is written to persistent reports.

**Not a production answer-guard or authoritative fact database.**
The E1 baseline deliberately does not change Satou's normal
LLM prompts, knowledge-store schema, source trust flags,
model routing, resource profiles, embedding lifetime, cloud
permissions or voice behavior. Reference snippets are fixed
benchmark data and are never silently injected into normal
dialogue.

**E1 Windows verification PASS (2026-11-09):** after correcting the SQLite file-handle cleanup bug, the user's Python 3.12 Windows run reported **40 focused tests: 39 passed, 1 symlink skip, zero failures/errors** and **1247 full tests: 1242 passed, 5 symlink skips, zero failures/errors**. The two new explicit handle-closure regressions passed. Before this fix, 11 temporary SQLite cleanup errors occurred; they no longer appear. These are **automated test results, not factual verification of stored sources or all model answers**. PR #26 stays Draft/unmerged.
Keep E1 Draft and stacked on D3a Draft PR #25.
Read [E1 evidence audit and grounding probe protocol](docs/SATOU_V517_E1_KNOWLEDGE_GROUNDING_BASELINE.md).

## SATOU v5.17-D3a — opt-in private automatic embedding diagnostics (DRAFT)

D3 user Windows regression **passed 1176 tests**
(1172 pass + four Windows symlink skips). Real `low-memory`
knowledge lookup found **14 indexed knowledge items**, returned a
Hollow Knight response, and left only Qwen3.5:2B in the local
resident-model snapshot. That observation was compatible with
`knowledge embed=0`, but **did not prove that `Ollama.embed()`
was actually called and returned a vector with `keep_alive=0`**.

D3a provides **manual, non-persistent, content-free observation**:

```text
/embedding-diagnostics status
/resource-profile low-memory
/embedding-diagnostics on
!local Jelaskan satu hal tentang Hollow Knight dari knowledge tersimpan.
/embedding-diagnostics status
/embedding-diagnostics off
/resource-profile off
```

The status command reports **counts only** for automatic hybrid
knowledge-query calls: provider attempts, successes, failures,
pending count, and last selected TTL (`0` or `30s`).
Nothing runs until the user sends a normal model request.
The tracker never receives or saves a prompt, query, source URL,
embedding vector, model name, exception text or credentials.
Counters exist in **RAM only**, are **OFF by default**, and are
deleted by `/embedding-diagnostics off`; `reset` clears
counts while keeping the selected diagnostic state.
Selection/status do not contact Ollama, NVIDIA or external
services. Manual indexing, research, model prewarm and
other embedding clients are not instrumented.

A successful entry with **TTL=0** means the automatic knowledge
adapter invoked the provider and received a result, not
that the retrieved evidence is factual or the GPU memory
was freed. If attempts are 0, the auto semantic path did
not execute or was ineligible; lexical fallback can still
produce an answer.

**New D3a offline tests are not yet validated on user Windows**.
D3a Draft PR is stacked on D3 #24; profile and diagnostics
remain default-OFF and no merge or GPU/autonomous actions
are authorized.

Read [D3a private embedding diagnostic validation](docs/SATOU_V517_D3A_EMBEDDING_DIAGNOSTICS.md).

## SATOU v5.17-D3 — explicit Interactive / Low Memory resource profiles (DRAFT)

The **D2 functional lifetime tests** on the user's 4GB NVIDIA GPU
confirmed the fast model unloading with `keep_alive=0`, Qwen and
embedding models expiring during idle, and **Qwen3.5:2b two-turn
warm reuse** at `chat=120s`: Ollama load stage **8.72s → 0.57s**.
These observations motivate a user-selectable latency/VRAM tradeoff;
they do **not** prove a universally best production default.

D3 adds a **global, RAM-only, default-OFF profile** for future local
inference calls. `/resource-profiles` and
`/resource-profile status` are read-only; use
`/resource-profile interactive` or
`/resource-profile low-memory` to select deliberately in the
text CLI; `/resource-profile off` returns to the existing
D2 opt-in (if enabled) or legacy keep-alive.
Optional startup environment:
`SATOU_RESOURCE_PROFILE=interactive|low-memory|off`,
default **off**.

| Profile | Direct fast | Direct chat | Auto hybrid knowledge query embed |
| --- | --- | --- | --- |
| Interactive | `0` | `120s` | `30s` |
| Low Memory | `0` | `30s` | `0` |
| Off (default) | Existing D2 or legacy | Existing D2 or legacy | Existing embed `30s` |

The **embedding override is scoped only to automatic hybrid knowledge
retrieval**. Manual indexing, unrelated Ollama processes, research
workers, voice prewarm and other providers keep their existing
independent lifetime policies. No profile selection invokes Ollama,
reads the GPU, downloads, or force-unloads a model, and it does not
affect cloud permissions or persist profile choices to SQLite.
Satou retains **one TaskFrame history per task**; the profile is
global because device memory is shared.

**D3 focused and full Windows tests have not been run yet**;
Draft PR stays unmerged. See [D3 Resource Profiles design and Windows acceptance](docs/SATOU_V517_D3_RESOURCE_PROFILES.md).

## SATOU v5.17-D2 — on-demand model residency & optional bounded lifetime (DRAFT)

D1's **34/34 focused** and **1115 total Windows tests**
(1111 pass, 4 expected Windows skips) passed on
2026-11-08. Live CRM/Gaming TaskFrame scope and
manual model pins were restored correctly.
The observed peak of **3827 MiB** GPU allocation
on the 4GB laptop indicates **very little VRAM
headroom**; 3094 MiB persisted after inference,
but that alone does not identify which model
or GPU process holds the allocation.

D2 adds `/residency-status`: explicitly fetch a
bounded **read-only localhost Ollama `/api/ps`**
snapshot plus NVIDIA telemetry, without inference,
model pull, unload, cloud or database writes.
`/residency-policy` shows in-RAM lifetime settings.

Default **`SATOU_MODEL_LIFETIME_ENABLED=false`**
preserves existing `SATOU_OLLAMA_KEEP_ALIVE`.
If explicitly enabled after Windows tests, direct
text/voice chat sends `keep_alive=0` for fast
and `keep_alive=30s` for chat by default;
both are strictly bounded and configurable.
This **does not force-stop other models**,
control VRAM processes, or change power/fans,
and may increase cold-start latency.

The new D2 tests and live smoke are still
**pending user Windows validation**.
See [D2 resource residency operations](docs/SATOU_V517_D2_RESOURCE_RESIDENCY.md).
Keep this D2 branch Draft, unmerged, and flag OFF.

## SATOU v5.17-D1 — Model Registry & Sticky Router (DRAFT)

**Default OFF**. Satou can now keep a deterministic, per-TaskFrame
manual role pin (`fast` or `chat`) in RAM while preserving the one
shared task history and one persona. The code only routes to the
**already configured local models** (`SATOU_MODEL_FAST` and
`SATOU_MODEL_CHAT`); it **never pulls models, grants cloud use,
installs an alternate family, or changes the GPU**.

After enabling `SATOU_STICKY_ROUTER_ENABLED=true` temporarily,
the text CLI offers:

- `/model-registry` — show configured roles, **not installed-state claims**
- `/model-status` — show active task/general scope and current pin
- `/model-preview TEKS` — predict backend without inference/HTTP or printing the prompt
- `/model-pin fast` / `/model-pin chat` — explicitly pin the current scope
- `/model-unpin` — return to conservative policy in that scope

Ordinary questions and active TaskFrames remain on the main chat model.
Only four short, explicitly allowlisted, low-stakes phrases in
**general chat** are eligible for automatic use of the small
fast model. After a topic changes to something complex,
the router escalates to the chat role rather than
blindly sticking with fast. `!fast`, `!local`, and
existing opt-in `!cloud` always override for **one turn only**.

This is **not** an all-purpose automatic model selector,
not a resource scheduler, and not proof that 0.8B is
accurate on hard tasks. The B-stage thermal guard remains
independent and default OFF. Ollama's configured
`keep_alive=30m` still permits GPU memory residency
after switching between models. See
[the v5.17-D1 operating protocol](docs/SATOU_V517_D_MODEL_REGISTRY_STICKY_ROUTER.md)
before running Windows tests or live inference.

## SATOU v5.17-C — explicit TaskFrame / context switching (DRAFT)

This branch adds a **default-OFF**, RAM-only TaskContextManager. A
single Satou identity can keep up to **five** named task transcripts
separate, pause/resume work and carry the currently active task across
explicit `!fast` / `!local` model changes.

After enabling `SATOU_TASK_CONTEXT_ENABLED=true` in a *temporary*
CMD/PowerShell environment, the **text CLI** supports
`/task-start JUDUL`, `/task-list`, `/task-switch ID`,
`/task-pause`, `/task-close ID`, `/task-brief TEKS`,
`/task-brief-clear`, and `/reset`. Start a new task with
`/task-start CRM`, then record its user-authored context using
`/task-brief Saya mengembangkan modul inventory CRM di Laravel.`
**without** asking the LLM to generate an acknowledgment.
A first Ollama reply that terminates with `done_reason=length`
can recover the original user input as low-trust RAM-only task
context (not a successful chat turn). Task titles stay
out of model prompts, and additional task brief data
is not forwarded to the cloud by default.

No automatic topic classification, cloud grant, database migration,
background processing or tool execution is introduced. TaskFrames
are lost when Satou exits. Windows regression and real-model
acceptance are **pending**; the existing v5.17-B Thermal Guard
remains default-OFF.

See [v5.17-C Unified Task Context protocol](docs/SATOU_V517_C_UNIFIED_TASK_CONTEXT.md)
for examples, limitations, and focused test commands.

## SATOU v5.17-B — generation reliability + optional thermal guard (DRAFT)

- **Non-streaming Ollama truncation** (`done_reason=length`) now raises a
  provider error rather than returning a partial answer as complete.
- **Default-OFF NVIDIA thermal admission**: guarded direct text/voice local
  requests, one direct inference at a time, optional mid-stream checks,
  caution thresholds 80/85/75°C (warn/stop/resume).
- Read-only diagnosis: in CLI `/thermal-status`, or from terminal:

```bat
python -m scripts.thermal_check --samples 6 --interval 3
```

This branch is **not merged or Windows-validated yet**. Do **not** assume
it guarantees 24/7 thermal safety: blocking non-streaming calls, external
Ollama processes, standalone benchmarks and other research providers
are outside the new guard's active thermal interrupt scope.
See [v5.17-B reliability and thermal protocol](docs/SATOU_V517_B_RELIABILITY_THERMAL.md)
for exact limitations, opt-in, and Windows regression commands.

## Piper TTS (offline Indonesian voice)

Piper now runs through the maintained **Python API**: an ONNX voice model is
loaded only once (CPU), reused between responses, and reports separate
**synthesis** and **playback** timings. Windows SAPI remains the default
fallback when the model isn't configured; Edge-TTS is optional.

Install using `pip install -r requirements-piper.txt`, download both
`id_ID-news_tts-medium.onnx` and `.onnx.json`, then configure
`SATOU_PIPER_MODEL` in `.env`. Verify standalone with
`python -m scripts.test_piper --play` before using voice chat.

**[Detailed Piper setup for Windows](docs/PIPER_SETUP.md)**

## SATOU v5.10.2 + v5.11 — Quality Guard and local Hybrid Research Queue

**Windows-verified baseline:** 464/464 unit tests (v5.10.1). New
v5.10.2/v5.11 features have **37 new offline regression tests**;
target **501**, pending new Windows test run.

v5.10.2 adds a **policy-versioned, immutable, local-only semantic
quality warning** table. Use `/knowledge-quality-scan [1-20]` and
`/knowledge-quality-audit [1-20]` to inspect model mislabelling:
subjective masterpieces evaluated as objective facts; releases or
locations incorrectly labelled subjective; sales numbers needing
independent corroboration. The original 15 historical reviews are
never rewritten. Warnings are not new `verified` labels.

v5.11 adds an **additive SQLite local gap queue**, not web automation.
Enable `SATOU_RESEARCH_MODE=hybrid` and
`SATOU_RESEARCH_LOCAL_QUEUE=true` (and existing Knowledge/Claims
switches). Commands: `/research-status`,
`/research-plan CLAIM_ID`, `/research-enqueue CLAIM_ID`,
`/research-queue [1-20]`, `/research-local JOB_ID` and
`/research-cancel JOB_ID`. Job states persist after a restart
but do **not** persist authorization to spend API credits.
Opinion and inconsistent-reason gaps are routed to
`needs_human_review`, while missing-source gaps reach
`needs_web_permission`; neither state authorizes a web request.
`/research-run` explicitly refuses internet until the
separate consent-gated v5.12 feature is implemented. No
background scheduler is currently attached, regardless of
`SATOU_RESEARCH_BACKGROUND_LOCAL`.

No old Knowledge Store, personal memory or cache rows are deleted;
no Gemini, Tavily, SerpApi or Ollama calls occur in these new
quality/queue commands. See [v5.11 Windows validation](docs/HYBRID_RESEARCH_V511.md) and
[design](docs/HYBRID_RESEARCH_DESIGN.md).

## Satou v5.10.1 — Structured evidence review reliability

**Windows-verified baseline:** v5.10 stage 1 passed **432/432 tests**
(26/26 focused Evidence Review). Live store: 15 candidate claims,
4 rule-only `insufficient` reviews, 11 evidence pairs pending, and
0 stored reviews from local Qwen; Tavily/SerpApi usage unchanged.

v5.10.1 asks Ollama **localhost** for structured JSON via the
optional `format` JSON Schema of `/api/chat` rather than only
prompt-based instructions. Strict Python validation still rejects
incorrect verdict/reason pairs, unsupported fields, `verified`
labels and scores. A single extra **local format retry** is permitted
only for `invalid_json`/`invalid_schema` on an explicitly
requested `/knowledge-review` command; no retries for semantic
insufficiency, runtime or database errors. Set
`SATOU_KNOWLEDGE_REVIEW_FORMAT_RETRY=false` to disable retries.

New `/knowledge-review-diagnostics` shows only aggregate failure
codes (`invalid_json`, `invalid_schema`, `model_error`,
`storage_error`, `stale_evidence`) and counts;
old unclassified attempts appear as `legacy_unknown`.
No raw model output, quotes, URLs or exception details are stored
in new diagnostic tables. Historical reviews, status `candidate`,
source snippets and local embeddings are preserved. No web, cloud,
background review, fact promotion or model training occurs.

**32 new offline regressions**, so **464 expected total tests**,
pending Windows verification. Read the
[v5.10.1 setup and validation guide](docs/KNOWLEDGE_V5101.md).

## Satou v5.10 (stage 1) — Opt-in local evidence entailment

**Windows-verified baseline:** v5.9.4 passed **406/406 unit tests**.
Live saved knowledge currently has 15 source-linked candidate claims,
9 of 10 excerpts processed, and original sources/embeddings preserved.

v5.10 stage 1 adds **manual quote-level model assessments** in new
SQLite tables, separate from existing candidates and personal memory.
`/knowledge-review [1-5]` asks the **local** Ollama model whether an
exact source quote entails, explicitly contradicts or insufficiently
supports a candidate claim. Deterministic checks mark ambiguous
source anchors and subjective opinions as insufficient first, without
using the model. All results are **assessments**, not verified truth.
`claim.status` is never promoted from `candidate`.

A review links to its claim, quote, source, local reviewer model
and content fingerprint. Matching reviews are skipped on rerun,
source changes create a new historical review rather than overwrite
old evidence, and failed reviews remain pending but move behind
untried pairs. Commands `/knowledge-review-stats` and
`/knowledge-reviews [1-20]` inspect model assessments.
Enable explicitly in private `.env`:

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_MODEL=qwen3.5:2b
```

There are **26 new offline regressions** (target **432 tests**,
pending Windows confirmation). No cloud/web request, automatic
verification, status promotion, semantic conflict aggregation, or
retraining occurs. A model may still misjudge entailment.
[Implementation scope and Windows testing](docs/KNOWLEDGE_V510.md).

## Satou v5.9.4 — Extraction failure diagnostics and one JSON-only retry

**User Windows baseline:** 382/382 unit tests passed after v5.9.3.
Live extraction from stored sources retained 14 candidate claims,
8/10 processed sources and 2 pending, with 4 legacy candidates
flagged by the read-only quality audit.

For a manually invoked `/knowledge-extract`, failures are now
reported using fixed codes such as `invalid_json`,
`quote_mismatch`, `unsupported_entity` and `model_error`.
`/knowledge-extract-diagnostics` prints aggregate persistent
failure counts. **Only fixed codes and counters are stored in the new
diagnostic table**; original source excerpts and URLs remain in their
pre-existing Knowledge Store tables. Raw model replies and errors are
not stored by diagnostics. Prior failures are reported as
`legacy_unknown`, never retroactively guessed.

One extra **local-only** Qwen call is allowed solely to repair
invalid JSON/schema formatting, never to bypass evidence rejection.
Configure `SATOU_KNOWLEDGE_EXTRACT_FORMAT_RETRY=false` to disable
this extra request. Existing web cache, memory, sources, vectors,
claim statuses and provider-specific `YA` confirmation are
unchanged. No background extraction, automatic cloud calls,
fact promotion or truth certification is introduced.

**24 offline regressions added; 406 tests expected**, pending Windows
verification. Read [Knowledge v5.9.4 setup and testing](docs/KNOWLEDGE_V592.md).

## Satou v5.9.3 — Candidate evidence quality hardening

**User Windows verification:** v5.9.2 passed **376/376 tests** and
**24/24 claim extraction tests**. Real local Qwen3.5 2B extraction
produced candidate claims but some responses failed, and several
accepted candidates used unsupported CN/Global timing, event names,
ordinals, or context-dependent subject references.

The latest update adds conservative mechanical checks for unsupported
names, acronyms, ordering and ambiguous references; the local
extraction prompt now requests self-contained claims bounded by
the selected source quote. Historical candidate records are never
altered automatically. New **`/knowledge-claim-audit [1-20]`** is a
read-only quality triage for saved claims, not a fact-verification
or deletion command. All claims remain candidate. No cloud/web API
calls or database reindex are required.

**Six new offline regression tests** added: **382 expected**,
pending Windows verification. Full notes:
[Knowledge v5.9.2-3](docs/KNOWLEDGE_V592.md).

## Satou v5.9.2 — Manual atomic claim candidates (experimental)

**Verified Windows baseline:** 352/352 tests from v5.9.1.
This milestone adds explicit, local-only extraction of **candidate
factual claims** from stored web excerpts. Each candidate links to
an exact supporting quote, source record and source URL in
`satou_knowledge.db`, while existing FTS5 and embeddings remain intact.
The new claimant tables are only initialized when explicitly enabled.

Set `SATOU_KNOWLEDGE_CLAIMS_ENABLED=true` and optionally
`SATOU_KNOWLEDGE_EXTRACT_MODEL=qwen3.5:2b` in private `.env`.
Commands: `/knowledge-extract [1-5]`, `/knowledge-claims [1-20]`,
and `/knowledge-claim-stats`. No automatic extraction, web search
credits, model training, cloud calls, or claim promotion occur.
**Evidence quote matching is NOT truth verification**: extracted
claims remain marked `candidate` and are not treated as trusted facts
by Qwen. 24 new offline tests were added; expected total **376**,
pending user Windows verification.

[Setup, limitations and tests](docs/KNOWLEDGE_V592.md).

## Satou v5.9.1 — Hybrid topic precision

**User Windows verification:** v5.9 passed **347/347** tests,
including **22/22 semantic tests**. Ollama `embeddinggemma` indexed
**10/10 saved web excerpts** without changing web search API usage.

The live hybrid query `/knowledge-search Arknights` incorrectly
included an unrelated Hollow Knight: Silksong article as a third
result. The latest hotfix requires semantic candidates to match an
identified query subject when lexical retrieval already has a strong
topical anchor, rather than treating cosine similarity as proof of
entity identity. Semantic-only paraphrases still work if no strong
lexical anchor exists. No game-specific knowledge was added, and
nothing is deleted or reindexed. **5 new offline tests** were added:
**352 expected**, pending Windows verification.

[Details and Windows testing](docs/KNOWLEDGE_V59.md).

## Satou v5.9 (stage 1) — Opt-in semantic/hybrid knowledge search

Windows-verified v5.8.1 baseline: **325/325 tests passed**, with
generic topic-aware source ranking. New v5.9 adds a **local-only,
explicit manual** embedding index in the existing knowledge SQLite
database. It uses Ollama `/api/embed` in batches, model-isolated
vectors, cosine similarity and bounded hybrid FTS5 + semantic ranking.
Previously saved source excerpts and provenance remain untouched.

Set `SATOU_KNOWLEDGE_SEMANTIC_ENABLED=true` and
`SATOU_KNOWLEDGE_RETRIEVAL_MODE=hybrid` in private `.env` and
install `embeddinggemma` in local Ollama when you choose to.
`/knowledge-index` indexes up to 10 pending notes per run (maximum 12).
`/knowledge-search <topic>` and optional local-Qwen context now
use hybrid retrieval, with safe lexical fallback if embeddings
are unavailable. This does not perform cloud API calls,
automatically scrape or search the internet, or train the model.

Read [v5.9 setup and test guide](docs/KNOWLEDGE_V59.md).
**22 new offline regression tests** added; **347 total expected**,
pending Windows verification.

## Satou v5.8 (stage 1) — Opt-in offline knowledge foundation

Satou can now preserve *source-linked web evidence* separately from user
memory and temporary search cache, with SQLite FTS5 search, normalized
exact-duplicate suppression, URL provenance and freshness timestamps.
These notes are **unverified web excerpts**, not facts or model weights.
All settings default to **off**.

Enable `SATOU_KNOWLEDGE_ENABLED=true`, optionally
`SATOU_KNOWLEDGE_AUTO_SAVE=true` after consented searches and
`SATOU_KNOWLEDGE_CONTEXT=true` for local Qwen text/voice retrieval.
Commands: `/knowledge-stats` and `/knowledge-search <topic>`.
The database does **not** automatically train the model, send
anything to cloud, fetch web pages or spend search credits; existing
provider-specific uppercase `YA` remains required.

For setup, privacy limitations and regression tests see
[Knowledge v5.8 documentation](docs/KNOWLEDGE_V58.md).
Semantic deduplication, knowledge consolidation, idle scheduler, and
adaptive reasoning models remain future stages.

## Satou v5.7.5 — Better source filtering and /search-cache

User-verified Windows v5.7.4 baseline: **288/288 tests passed**.
The original Arknights release-date search still showed Endfield
news under generic titles such as "Instagram", so the filter now
also checks explicit Endfield references early in generic-titled
source snippets (without discarding original-Arknights sources
that merely mention the spin-off).

The new read-only `/search-cache` command reports enabled/disabled
status, live and expired entry counts, and configured TTL. It never
prints query text, cached snippets, URLs, or API keys. It also
does not call search APIs or models. For usage estimation, continue
using `/search-usage`.

**8 regression tests added**, **296 expected total** pending
Windows verification. See [search docs](docs/WEB_SEARCH_V54.md).

## Satou v5.7.4 — Better casual chat and banner schedule grounding

The Windows baseline for v5.7.3 passed **277/277** offline tests,
but live chat exposed two gaps: `apa kau tau game Arknights` reached
Qwen and prompted fabricated gameplay details, and a Tavily-backed
November banner answer mixed **CN** dates and operator rosters.

Satou now recognizes colloquial game-introduction phrases without
guessing facts. For banner schedule questions with explicitly labelled
regional date ranges in source snippets, a deterministic formatter
reports only sourced banner names and exact date intervals, with
citation indexes and explicit CN-versus-Global warnings. It does not
fabricate character rosters or trigger additional API calls.
If evidence is incomplete, it says so instead of improvising.

**11 new offline regression tests**, **288 expected total**
pending Windows verification. More details in
[search docs](docs/WEB_SEARCH_V54.md).

## Satou v5.7.3 — Natural release questions & safer small-model chat

The Windows v5.7.2 baseline passed **268/268 tests**. A live
conversation nevertheless showed Qwen3.5:2b confusing Arknights with
Genshin Impact and inventing a release date.

Natural-language questions such as `kapan arknights rilis?` now go
through the existing **consent-gated research suggestion** in Smart
Web mode rather than silently receiving an unverified local answer.
The search still requires an explicit uppercase `YA`; refusal spends
zero credits. A narrow game-recognition request such as `apakah kamu
mengetahui game Arknights?` gets a safe non-factual introduction
rather than an unsupported guess. Both text and voice stream paths
are covered.

This is not complete fact checking of the local model. **9 regression
tests** bring the target to **277**, pending Windows verification.
[Details](docs/WEB_SEARCH_V54.md).

## Satou v5.7.1 — Follow-up context and source-mismatch fix

Live tests found two critical problems: a follow-up Arknights
operator-banner question searched generic terms and returned Genshin
sources; a Silksong DLC answer confused dates for the base game,
soundtrack and speculative expansion.

Satou now appends the **previous user-stated game title** when a web
follow-up omits its subject, shows the full expanded query before
the mandatory `YA`, and rejects sources that do not mention the
inherited game. It also treats a DLC source's `Release Date: TBC`
as uncertainty rather than inventing a specific date. Release-year
questions are more likely to suggest checking the web.

This does **not** eliminate offline small-model hallucinations; for
important dates and named entities, prefer consented `/research`
over local Qwen guesses. 12 regression tests were added; **264
expected** after the earlier Windows-verified 252 baseline.

## Satou v5.7 — Search Manager and evidence screening

New general query-term relevance filter excludes clearly off-topic
search snippets, including the real-world game/company ICEY collision.
Qwen research outputs are checked for unsupported multi-digit claims
and invalid source citations (a conservative heuristic, not complete
fact checking).

`/search-usage` shows approximate monthly request attempts by
provider. An optional SQLite cache avoids spending new API credits on
repeated searches; it is disabled by default to avoid saving web
snippets without permission. Tavily remains the default recommended
provider, and an opt-in SerpApi fallback **always requires a separate
uppercase `YA`** before making its own network request.

```dotenv
SATOU_SEARCH_PROVIDER=tavily
SATOU_WEB_RELEVANCE_FILTER=true
SATOU_WEB_CACHE=false
SATOU_WEB_CACHE_TTL=3600
SATOU_WEB_MONTHLY_LIMIT=0
SATOU_WEB_FALLBACK_PROVIDER=off
```

See [web documentation](docs/WEB_SEARCH_V54.md) for privacy, estimates,
setup and limits. Existing 234 offline Windows tests passed in v5.6;
18 new tests bring v5.7 to **252 expected** pending verification.

## Satou v5.6 — Tavily Search API option

**Tavily** is now a supported Internet search provider for Python
alongside existing SerpApi, Brave, and legacy Google Custom Search.
Recommended for low-cost AI research; its free plan includes
1,000 credits/month, with basic search costing 1 credit/request
(pricing as of November 2026).

Configure your **private** `.env` (never commit real API keys):

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=tavily
TAVILY_API_KEY=YOUR_PRIVATE_KEY
SATOU_TAVILY_DEPTH=basic
```

`/search QUERY` returns bounded Tavily result snippets; `/research
QUESTION` uses the same sources in local Qwen. Every network query
requires explicit uppercase `YA`. For SerpApi, set
`SATOU_SEARCH_PROVIDER=serpapi` instead; it is **not** triggered
automatically when Tavily errors or yields no results.

[Full web search instructions](docs/WEB_SEARCH_V54.md).

## Satou v5.5.1 — search entity precision

Live v5.5 Windows testing passed 209/209 unit tests but exposed two
wrong-target searches: **ICEY** the PC game was confused with the ICEY
Games app developer, and the original **Hollow Knight** was confused
with its sequel *Silksong*. A small explicit entity-intent layer
clarifies these two searches before approval, filters clearly
irrelevant results, and refuses to fabricate an answer when all
results are off-target. It never automatically retries or spends
more SerpApi quota. 10 new offline regression tests are included;
219 tests are expected before Windows verification.

## Satou v5.5 — opt-in Smart Web Search Routing

If enabled, local Qwen3.5 may judge whether a typed question needs
fresh Google Search evidence. Satou then **asks for uppercase `YA`
before any SerpApi query**. Invalid router output falls back to
ordinary offline chat, and personal SQLite facts are not included
in the routing request. No automatic voice web searches.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=serpapi
SERPAPI_KEY=YOUR_PRIVATE_KEY
```

Default `SATOU_WEB_ROUTER_MODE=suggest` preserves v5.4 behavior.
Smart mode uses an additional local Qwen request for questions that
need classification; it may be slower but consumes no API quota unless
the exact search query is confirmed. See
[web search documentation](docs/WEB_SEARCH_V54.md).

## Satou v5.4.2 — evidence-first research and search suggestions

A real Windows test exposed a severe Qwen3.5:2b research hallucination:
sources gave a release date, but Satou responded that no date existed.
Research prompts now prioritize recent source snippets over older
assistant statements and check obvious release-date contradictions.
Unsupported claims are replaced by source-linked excerpts. For DLC
questions, the original game's launch date is not mistaken for DLC
confirmation.

With `SATOU_WEB_SEARCH_MODE=manual`, a normal text question clearly
requesting recent information now **suggests `/research` without
automatically searching** or spending SerpApi quota. You still must
type `YA` for any actual search. This remains a lightweight partial
guard against hallucinations, not general automated fact-checking.

**[Grounding and tests](docs/WEB_SEARCH_V54.md)**

## Satou v5.4.1 — Google Search through SerpApi

For new installations, use **Google results via SerpApi** rather
than Brave. The browser's free Google search is not an unlimited,
free Python search API. Google's old Custom Search JSON API is closed
to new customers in 2026 and sunsets for eligible existing customers
in January 2027.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_SEARCH_PROVIDER=serpapi
SERPAPI_KEY=YOUR_PRIVATE_KEY
```

Satou also supports `google_legacy` for existing Google Custom
Search API customers with both an eligible API key and a `cx` search
engine ID. Every query still requires uppercase `YA` consent.
See [Web Search setup](docs/WEB_SEARCH_V54.md).

## Satou v5.4 — manual web search (preview)

Use a Brave Search API key to opt into **read-only Internet search**.
`/search QUERY` displays source links and snippets; `/research QUESTION`
retrieves them and asks **local Qwen3.5** to generate a source-aware
answer, with relevant local SQLite memory when useful. Every query
requires explicit uppercase `YA` permission; no voice or automatic
web tool execution is enabled.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
BRAVE_SEARCH_API_KEY=YOUR_PRIVATE_API_KEY
```

Default is `SATOU_WEB_SEARCH_MODE=off`. Avoid putting private details
in search queries. v5.4 adds 12 offline security and integration tests,
and needs a real API key for live tests.

**[Web Search v5.4 setup and safety guide](docs/WEB_SEARCH_V54.md)**

## AI Core v5.3 — contextual memory retrieval (preview)

The user verified **157/157 Windows tests** for v5.2. This optional
retriever ranks local SQLite facts by topical aliases and short follow-up
questions, rather than relying only on exact word matches. It selects a
bounded set of facts and passes them to Qwen3.5 in **model** response mode.

```dotenv
SATOU_MEMORY_RESPONSE_MODE=model
SATOU_MEMORY_RETRIEVAL_MODE=contextual
SATOU_MEMORY_FACT_LIMIT=5
SATOU_MEMORY_FACT_BUDGET=700
```

These are opt-in settings; the stable `direct`/`lexical` defaults
remain unchanged. This is lightweight **contextual keyword retrieval**,
not vector embeddings or unrestricted LLM database access.

**[Contextual Retrieval v5.3 guide](docs/CONTEXTUAL_RETRIEVAL_V53.md)**

## AI Core v5.2 — opt-in model-mediated memory (preview)

The v5.1.2 baseline passed **150/150 Windows tests**. In this preview,
`SATOU_MEMORY_RESPONSE_MODE=model` asks Qwen3.5 to reason about memory
questions using relevant local SQLite facts and recent chat history,
instead of relying on fixed response templates. Text and streamed voice
both use the same retrieved memory. `direct` remains the default and
safe fallback while AI grounding is evaluated.

The AI cannot execute arbitrary SQL. Memory writes remain manually
controlled by default.

**[Model-Mediated Memory v5.2 setup](docs/MODEL_MEDIATED_MEMORY_V52.md)**

## AI Core v5.1 — reliable direct memory recall

After the first v5 Windows test (**136/136 passed**), a real interaction
showed Qwen3.5 incorrectly answering `Siapa nama saya?` even though
`user.name` was already stored. The fix formats narrowly matched
memory questions **directly from local SQLite** rather than letting the
LLM guess. Normal open-ended conversations still use the LLM.

```text
Siapa nama saya?
Siapa nama kamu?
Apa yang kamu ingat tentang saya?
Apa yang saya suka?
```

Direct memory recall works for both text and voice, respects deleted facts,
and never confuses the user's name with Satou's identity. No voice/PC tool
permission changes. See **[v5.1 memory recall guide](docs/MEMORY_RECALL_V51.md)**.

## AI Core v5 — Companion Memory

Satou now stores small structured facts in a separate SQLite table,
with `user` and `assistant` namespaces. Existing memories and tool
audit data are preserved.

```text
/remember-fact Nama saya Budi.
/remember-fact Saya suka Hollow Knight.
/remember-fact Nama kamu adalah Satou.
/facts
/forget-fact ID
```

Relevant facts are retrieved locally for regular conversation. Automatic
fact capture is **off by default** (`SATOU_COMPANION_AUTO_CAPTURE=false`);
it can be opted into for a very small set of positive, unambiguous
sentences. Sensitive details and uncertain voice transcripts are not
intentionally auto-saved. No new packages or models required.

**[Companion Memory v5 setup, safety and tests](docs/COMPANION_MEMORY_V5.md)**

## Voice v4.3 — spoken confirmation

Uncertain Whisper transcripts now also receive a short spoken confirmation
through the already configured TTS backend, while the console shows the full
transcript. The prompt uses a separate cancellable worker (no Ollama call);
**F8** accepts, **F9** re-records and **ESC** discards.

To turn off speech without removing text confirmation, use
`SATOU_VOICE_SPOKEN_CONFIRMATION=false`. Defaults to `true` in the
real Settings file. Existing PC tools remain text-only.

**[Voice v4.3 spoken confirmation and Windows tests](docs/VOICE_SPOKEN_CONFIRMATION_V43.md)**

## Voice Reliability v4.2 — transcript confirmation

Voice mode now checks ambiguous Whisper transcriptions before sending them
to the assistant. On a questionable transcript, **F8** confirms the visible
text, **F9** records again, and **ESC** discards it. The confirmation
prompt is currently printed in the terminal; spoken confirmation is
deferred until its audio interrupt state can be isolated safely.

`SATOU_VOICE_CONFIRMATION=true` enables this by default; adjust
`SATOU_VOICE_CONFIRM_LOGPROB=-0.85` to tune sensitivity. No audio
or transcribed voice text can approve PC tools.

**[Voice v4.2 setup and reliability notes](docs/VOICE_CONFIRMATION_V42.md)**

## AI Core v4.1 — LLM Tool Planning with User Approval

Local Qwen3.5 2B can now propose **one strictly validated read-only tool**
when the user explicitly types `/ask PERMINTAAN` in text mode.
Satou shows the proposed tool, JSON arguments and reason before requesting
uppercase `YA` confirmation. No model or voice output executes tools by itself.

```text
/ask Sistem operasi saya apa?
/ask Tampilkan daftar berkas di workspace
/ask Baca file notes.txt di workspace
/tool-audit
```

An SQLite audit stores only tool name, decision and timestamp (not file
content or prompt). All three prior read-only tools remain available via
`/tool`; no new package or GPU model is needed. Voice confirmation for
ambiguous transcripts remains a separate planned milestone.

**[AI Core v4.1 setup and safety checks](docs/AI_CORE_V41.md)**

## AI Core v4 — phase 1: explicit read-only tool registry

Satou now has a typed, allowlisted **read-only tool registry** for
`system_status`, `workspace_files` and `read_workspace_file`.
Try it in text mode:

```text
/tools
/tool system_status
/tool workspace_files
/tool read_workspace_file {"path":"notes.txt"}
```

**Security boundary:** tools run only when explicitly invoked via text CLI;
LLM output or transcribed speech cannot execute them. The workspace reader
is limited to existing text files inside `SATOU_WORKSPACE`; no shell,
file writes or deletions are available. Autonomous tool planning with
permission gates comes later.

Occasional speech transcription errors are tracked for a future
confirmation/re-recording flow, not changed in this milestone.

**[AI Core v4 plan and voice confirmation backlog](docs/AI_CORE_V4.md)**

## System clock (read-only, local)

Questions like `Jam berapa sekarang?` and `Tanggal berapa hari ini?`
are answered from the computer's current local clock, **not guessed by
Qwen3.5**. Works in both text and voice modes, does not require internet,
and does not execute shell commands. Check Windows time/time zone settings
if the returned time seems incorrect.

## v3.4.1 — response correctness

Voice streaming remains enabled, with a separate default **256-token** budget
(`SATOU_VOICE_MAX_TOKENS=256`). Basic Indonesian arithmetic uses a restricted,
read-only local calculator rather than trusting LLM guesses. If Ollama ends with
`done_reason=length`, a partial response is reported, not saved as complete.
The previous text mode output limit stays unchanged. No clock/time-zone or
mic/GPU configuration change was made.

**[Response correctness guide](docs/VOICE_RESPONSE_QUALITY.md)**

## Voice Engine v3.4 — live Ollama token streaming + Piper / F9 / ESC

Voice mode warms Qwen3.5 2B, Whisper and (if configured) Piper before
enabling F9. Ollama stays resident up to 30 minutes by default (adjust
`SATOU_OLLAMA_KEEP_ALIVE` if other GPU applications need VRAM).

```powershell
pip install -r requirements-piper.txt
python main.py --voice
```

- **F9**: toggle recording and send spoken text to the assistant.
- **ESC**: discard a recording or stop current playback / queued speech.
- **Ctrl+C**: exit voice mode.
- **Ollama streaming v3.4 (default with Piper)**: pass generated tokens into a
  sentence buffer; begin synth and playback before the entire answer is ready.
  Set `SATOU_LLM_STREAMING=false` to restore v3 full-response speech.
- **Piper v3 fallback**: split the complete AI response into phrases;
  synthesize subsequent phrases on a producer thread while playing the
  current phrase. Configurable via `SATOU_TTS_CHUNKED=true` and
  `SATOU_TTS_CHUNK_CHARS=145` in `.env`.
- `SATOU_TTS_CHUNKED=false` returns to the previous full-WAV mode.
- **Privacy**: Whisper, Ollama and Piper are local. Selecting Edge-TTS
  explicitly sends the response text to an online speech service.
- **Limits**: streamed speech still waits for a complete phrase before
  synthesis; pygame may introduce small pauses between chunks. ESC stops
  playback promptly, and stops reading the token stream when possible;
  a blocked Ollama read or active ONNX inference may still need time to end.
- Response history is saved only after Ollama has sent a successful completion;
  partially generated replies are not recorded as full assistant turns.

**[Voice v3.3 transcript/persona corrections](docs/VOICE_V33.md)** ·
**[Voice accuracy, microphone and emoji handling](docs/VOICE_QUALITY.md)** ·\n**[Voice v3.4 live-streaming setup and testing](docs/VOICE_V34.md)** ·
**[Voice v3 fallback](docs/VOICE_V3.md)** ·
**[Piper setup](docs/PIPER_SETUP.md)** ·
**[Performance troubleshooting](docs/VOICE_PERFORMANCE.md)**

## Local model plan

| Role | Default | Optional upgrade |
|---|---|---|
| Lightweight | `qwen3.5:0.8b` | `qwen3:1.7b` |
| Chat | `qwen3.5:2b` | `qwen3.5:4b` |
| Vision (future) | `qwen3.5:2b` | `gemma3:4b` |
| Embedding (future) | `embeddinggemma` | — |

`SATOU_NUM_CTX=4096` reduces memory pressure. Download extra models only if needed. Configure Ollama models in `.env`.

## Cloud provider (optional)

```powershell
pip install -r requirements-cloud.txt
```

Set `SATOU_ENABLE_CLOUD=true` and `GEMINI_API_KEY` inside `.env`. `!cloud` explicitly selects cloud, with no automatic forwarding of private data.

## Legacy memory migration

Back up old `memory.db` first; do not commit databases or API keys.

```powershell
python -m scripts.migrate_legacy_memory --source "C:\path\to\old\memory.db" --dest "data\satou.db"
```

Migration imports active memory facts, not raw conversations or embeddings; those will need fresh local indexing.

## Quality & safety

```powershell
python -m unittest discover -s tests -v
```

No automatic LLM tool execution, arbitrary shell, file deletion, or overwrite. Readable workspace is restricted. Screenshot, webcam, wake word, Live2D, autonomous multi-step tasks and semantic retrieval are planned. Mic/camera/screen should always have visible controls, with confirmation on risky actions.

## Structure

```text
main.py
satou/
  cli.py                 # CLI: --doctor, --voice, text commands
  settings.py            # .env configuration
  core/assistant.py      # chat/memory
  core/router.py         # local/fast/cloud overrides
  providers/ollama.py
  providers/ollama_stream.py # Ollama streamed NDJSON client
  providers/gemini.py
  memory/store.py       # legacy and structured local SQLite memory
  memory/extraction.py  # opt-in selective fact extraction
  memory/recall.py      # deterministic direct answers from SQLite
  memory/retrieval.py   # opt-in contextual fact ranking and follow-up retrieval
  tools/pc.py            # safe explicit PC commands
  tools/registry.py      # explicit read-only tool allowlist
  tools/planner.py       # LLM JSON proposal (no execution)
  voice/basic.py         # five-second voice demo
  voice/engine.py        # F9/ESC engine with a single listener\n  voice/tts.py           # TTS backend selection and timing\n  voice/piper_backend.py # cached CPU Piper model\n  voice/chunked.py       # v3 pipelined speech chunk generator/playback
  voice/live_stream.py   # v3.4 incremental Ollama token-to-speech pipeline
  voice/text_cleaner.py  # emoji-free TTS text
  voice/audio_quality.py # mic volume and Whisper confidence monitoring
  voice/transcript_correction.py # opt-in, exact phrase STT corrections
  voice/confirmation.py # F8/F9/ESC transcript confirmation gate
scripts/migrate_legacy_memory.py
tests/
```

Next: validate optional v5.2 model-mediated memory on Windows, then improve relevance retrieval and add a memory review queue, gated voice tools and screen/camera vision.


### Experimental v5.12 — queued web research (feature branch)

The opt-in `/research-run JOB_ID` command uses the existing per-request
uppercase `YA` approval path. It accepts only eligible `needs_web_permission`
research jobs, screens candidate text for obvious private data, and restricts
each foreground run to **one** provider request (no fallback). Cache hits do
not use credits. Results are ephemeral unless the existing independent
`SATOU_KNOWLEDGE_AUTO_SAVE=true` setting is enabled. No background web
research or automatic fact verification is introduced. See
[full setup and safety checks](docs/HYBRID_RESEARCH_V512.md). The v5.12.1 feature branch passed 522/522 Windows regression tests and one
consented Tavily search. The source wording audit is described in
[the v5.12.1 notes](docs/HYBRID_RESEARCH_V5121.md).


### Experimental v5.13 — claim-linked evidence provenance (feature branch)

New local-only `/research-evidence-audit CLAIM_ID` distinguishes evidence
*linked* to a candidate claim from merely relevant search results. It reports
stored URL hostnames, first-seen times, review fingerprint staleness, copied
wording, scope anchors and **potential review-label disagreements**. It does
not infer author, publisher independence, original reporting, or factual
truth; all historical claim and review rows stay unchanged. See
[v5.13 scope and verification](docs/HYBRID_RESEARCH_V513.md).


### Experimental v5.13 phase 2 — manual provenance registry (stacked feature branch)

The new local-only source annotation commands are `/provenance-stats`,
`/provenance-list [1-20]`, `/provenance-show SOURCE_ID`,
`/provenance-history SOURCE_ID [1-20]` and
`/provenance-annotate SOURCE_ID {"publisher":"..."}`.

**SOURCE_ID refers to a stored URL**, not to a claim or research job.
Each manually entered publisher, author, publication date, possible
source relationship and original URL stays `manual_unverified`.
Writes are off by default: to enable them, set
`SATOU_PROVENANCE_MANUAL_ENABLED=true` and restart. Each edit still
requires an exact, uppercase `YA` confirmation. Denial never writes
an annotation. Every edit appends a new version; existing knowledge,
claim statuses, review history, cache and personal memory are untouched.

See [v5.13 phase 2 setup and safety notes](docs/HYBRID_RESEARCH_V513_PHASE2.md).
This version remains a draft until the Windows regression suite passes.


### Experimental v5.13 phase 3 — Source Dependency Candidate Clustering

New local-only, read-only `/provenance-clusters [1-20]` evaluates the
newest saved source URLs as **candidate graph edges**. Signals are the
same saved knowledge item, an overlapping run of 12 words in two saved
excerpts, and `manual_unverified` source `possible_reprint` or
`possible_citation` annotations pointing uniquely to another saved URL.
The command never performs network searches, model calls, new annotations,
or fact verification; it does not change claim statuses or stored reviews.

Same hostname alone does **not** form a cluster. Connected components are
navigation groups and do **not** imply that every pair in a group is
related. Output shows Source IDs, sanitized hostnames and edge reasons,
not raw snippets or URLs. See
[v5.13 phase 3 documentation](docs/HYBRID_RESEARCH_V513_PHASE3.md).


### Experimental v5.13 phase 4 — Manual Dependency Review

The local candidate graph from phase 3 can now be reviewed **one direct
source pair at a time** using:

- `/dependency-review-stats` — counts candidate pairs and human review versions.
- `/dependency-review-list [1-20]` — pair IDs, current graph signals,
  latest human decision and stale-review warnings.
- `/dependency-review-show SOURCE_A SOURCE_B [1-20]` — local history.
- `/dependency-review SOURCE_A SOURCE_B DECISION` — append a decision
  only after showing the preview and obtaining an exact uppercase `YA`.

Allowed decisions are `possible_dependency`, `insufficient_evidence`,
and `rejected_hypothesis`. None means factually verified or independent.
The new `knowledge_source_dependency_reviews` SQLite ledger is created
only after an explicitly approved write. Every review is stored as
`manual_unverified`; no claim or evidence status is promoted.

Writing is **OFF by default**:
`SATOU_DEPENDENCY_REVIEW_ENABLED=false`.
This flag is separate from source provenance annotations. A candidate
must be a **direct pair edge within the latest 20 stored source URLs**;
shared hostname or mere membership in the same component is not enough.
Old decisions are marked stale if relevant source content or
provenance annotations change. Review history uses app-level append-only
versions and no automatic internet or model calls.

See [v5.13 phase 4 documentation](docs/HYBRID_RESEARCH_V513_PHASE4.md).
This branch is a draft until Windows regression testing has completed.


### Experimental v5.14 phase 1 — Unified Evidence Assessment

The local read-only command `/research-assessment CLAIM_ID` combines
**genuinely claim-linked** evidence, current local review verdicts,
all saved source URLs associated with the inspected evidence (including
multiple URLs per knowledge item), current/stale manual provenance
summaries, direct source-dependence candidates and human review history.

The output uses **diagnostic flags, not factual verdicts**:
`needs_more_evidence`, `possible_source_dependency`,
`human_review_required`, `audit_partial`, and
`independence_unconfirmed`. An absent candidate edge **does not**
establish independent corroboration. Rejected human source-dependency
hypotheses **never** promote claims or remove detector edges.

Bounds: at most 5 evidence records, 40 related URL records (newest),
and a candidate graph of the 20 newest saved URLs. Historical human
reviews with now-absent edges are counted as warnings. CLI shows fixed
diagnostic codes and record IDs, not raw claims, snippets, original
URLs, query strings or user private data.

This command requires only local Knowledge Store and Atomic Claims
enabled; **no Hybrid Research Queue, web API, cloud/local model,
permission prompt, new SQLite table, or database mutation**. It refuses
to initialize a missing knowledge database. See
[v5.14 phase 1 documentation](docs/HYBRID_RESEARCH_V514_PHASE1.md).
This experimental branch must be validated on Windows before merge.


### Experimental v5.14 phase 2 — Evidence Audit Timeline & Research Recommendations

Three new **foreground, read-only** commands extend the unified local
assessment:

- `/research-timeline CLAIM_ID [1-30]`: bounded UTC timeline of when
  a candidate claim was recorded, each relevant source URL was first saved,
  evidence was reviewed, provenance was annotated, and dependency
  relationships were manually reviewed. The timestamp is the local
  **recording/review time**, never an inferred publication date.
- `/research-next-steps CLAIM_ID`: deterministic, conservative research
  guidance from existing diagnostic flags; it only **prints** optional
  safe commands and **never executes** them or starts web searches.
- `/research-report CLAIM_ID [1-30]`: integrated terminal-only view of
  assessment, timeline and next steps. No file export or new persistence.

Each command enforces the same candidate-claim privacy gate as the
v5.14 Phase 1 assessment; only genuinely linked evidence and URL records
appear. Up to five evidence records and forty related URLs are inspected.
The timeline displays up to thirty events, with at most eighty fetched
per revision category. Stale/superseded manual revisions are distinguished,
and disappearing source-dependency edges do not establish independence.

No schema changes, SQL writes, provider/model calls, permission prompts,
background jobs, web credits or claim status promotion. A missing local
knowledge database is **never initialized** by these commands.

See [v5.14 phase 2 documentation](docs/HYBRID_RESEARCH_V514_PHASE2.md).
The feature is a **draft** until its Windows offline regression suite
passes.


### Experimental v5.14 phase 3 — Consent-Gated Research Audit Export

Two manual commands can persist sanitized evidence assessment snapshots:

- `/research-export CLAIM_ID json [1-30]`
- `/research-export CLAIM_ID md [1-30]`

Set `SATOU_RESEARCH_EXPORT_ENABLED=true` in your local `.env`
and restart to enable these commands. The flag is **OFF by default**
and **each** export still requires exact uppercase `YA` confirmation
after a preview. Denying the prompt does not create an export directory
or any file.

Reports go exclusively into the configured data directory's
`research_reports/` child. They use exclusive non-overwriting filenames,
are at most 64 KiB, and contain only allowlisted diagnostic IDs, labels,
bounded counts, UTC event times, historical review statuses, and action
codes. They explicitly remain `unverified` and exclude claim text,
source excerpts, titles, URLs, API keys, manual notes, and personal
memory. JSON and Markdown exports include the same stable SHA-256
comparison hash when the underlying *sanitized* audit is unchanged.

Before writing, Satou re-runs the local assessment and re-renders the
allowlisted content to detect changes since the consent preview.
No research jobs, cloud/local model calls, web credits, database
migrations, or claim status changes occur. Snapshots are **not**
authenticated fact checks or proofs of publisher independence.

See [v5.14 phase 3 documentation](docs/HYBRID_RESEARCH_V514_PHASE3.md).
The experimental branch should not be merged before Windows tests pass.


### Experimental v5.14 phase 4 — Offline Research Snapshot Comparison

Two new **strictly read-only** CLI commands operate on the locally
exported, sanitized JSON audit snapshots from phase 3:

- `/research-snapshot-list [1-20]`: list newest generated JSON snapshots
  under `SATOU_DATA_DIR/research_reports/`; show whether the snapshot's
  fixed schema, filename metadata and canonical SHA-256 are consistent.
- `/research-snapshot-compare OLD.json NEW.json`: compare two different
  validated JSON files for the **same Claim ID**, oldest first. Detect
  changes in diagnostic flags, counts, evidence review labels, scope
  warnings, source dependency candidate/review versions, timeline
  visibility and recommendation codes. Does **not** rewrite reports.

The reader rejects traversal, arbitrary paths, unrecognized JSON keys
and code labels, non-candidate `verified` statuses, unsupported versions,
mismatched digests, oversized input, symbolic links and different claims.
File scans are limited to 500 directory entries; at most 20 entries
are listed and 40 changed lines are printed. Bounded audit/timeline
coverage is always called out. An absent timeline event does **not**
prove deletion, and a matching hash is **not authenticity or fact proof**.

Markdown files are human-readable exports and are **not parsed** by
this structured comparison tool. Create a second JSON export with the
existing exact `YA` approval before testing a comparison if only
one JSON file exists.

No new setting or export permission is needed to **read** existing
snapshots. Comparison does not call web services, models, research jobs,
SQLite or write to disk. See
[v5.14 phase 4 documentation](docs/HYBRID_RESEARCH_V514_PHASE4.md).
This remains a stacked draft until Windows tests pass.


### Experimental v5.15 phase 1 — Local Conversational Research Advisor

An optional **local-first research intelligence layer** can intercept
ordinary text or voice requests that explicitly mention one numeric
candidate Claim ID, e.g. `cek bukti klaim 13` or
`Apa kekurangan bukti untuk klaim nomor 13?`. The response is
deterministic and **UNVERIFIED**, summarizing the existing Phase 1
assessment flags and up to three suggestions from the Phase 2
recommendation rules. The advisor **never** states that evidence is
independent or a claim is verified.

Set `SATOU_RESEARCH_ADVISOR_ENABLED=true` (default **false**)
alongside `SATOU_KNOWLEDGE_ENABLED=true` and
`SATOU_KNOWLEDGE_CLAIMS_ENABLED=true` in your local `.env`,
then restart. With the flag OFF, ordinary chat/voice behavior stays
unchanged. Any utterance with no explicitly written numeric Claim ID,
or more than one distinct ID, is never resolved by guesswork.
Explicit `/research-*` and `!cloud` / `!local` / `!fast`
commands remain separate.

When enabled and a supported intent is present, text and voice-stream
responses use a **query-only, existing-file SQLite** connection; they
do not initialize tables, save conversation history, make a model call,
invoke web search, request consent or create a job. In the CLI, this
opted-in advisory takes precedence over the smart web router to avoid
misrouting local audit questions into an HTTP workflow. Public-candidate
privacy rules, bounds of 5 evidence/40 URLs/20 cluster sources, and
fixed output codes from v5.14 remain enforced.

See [v5.15 phase 1 documentation](docs/RESEARCH_INTELLIGENCE_V515_PHASE1.md).
This branch is experimental and requires Windows regression testing
before merge.


### Experimental v5.15 phase 2 — Context-Aware Research Dialogue

After a successful local **explicit Claim ID** audit such as
`cek bukti klaim 13`, a narrow, allowlisted follow-up can reuse that
ID: `Apa kekurangannya?`, `Apa langkah berikutnya?`,
`Bagaimana sumbernya?`, or `Bagaimana statusnya?`.
Responses are deterministic, **UNVERIFIED**, and **read-only**;
no claim body, provider URL, excerpt or personal memory is shown.

The optional flag `SATOU_RESEARCH_DIALOGUE_ENABLED` remains
**false by default** and requires the existing
`SATOU_RESEARCH_ADVISOR_ENABLED` and Knowledge/Claims flags
to use real stored claims. Context lasts at most **5 minutes**
and contains only a numeric Claim ID plus timestamp **in RAM**
per Assistant instance. It is cleared when the user changes topics,
uses an explicit slash/model command, provides an ambiguous or
invalid Claim ID, or the evidence no longer passes privacy checks.
Interrupted voice streams never commit pending context.

These follow-ups bypass the optional smart web router **only when**
a matching active local context exists. No hidden internet
request, new research queue item, model call or file/database
write is permitted. The real `.env` and standing online
permissions are not modified by this experimental branch.

See [Phase 2 dialogue](docs/RESEARCH_INTELLIGENCE_V515_PHASE2.md)
and the [Answer Verification Engine roadmap](docs/ANSWER_VERIFICATION_ROADMAP_V516.md)
for future adaptive/background checking and **separately approved**
bounded online searches.


### Experimental v5.16 phase 1 — Answer Claim Candidate Preview

The new **manual-only, deterministic** `/answer-candidates [1-5]`
command previews potential fact statements from the **last fully
completed** local Qwen, fast, optional Gemini or previously consented
web-research reply. Candidate detection uses a conservative
year/number/location pattern and expressly **does not fact-check,
run a search, make a model call, create a research job, or insert
LLM output into Knowledge Store**. No evidence source is inferred
from the answer. Every candidate is labelled `UNVERIFIED`.

The optional `SATOU_ANSWER_CANDIDATES_ENABLED` setting is **false by
default**. When enabled, the buffer holds at most **five candidate
sentences** in RAM for **five minutes**, not the complete answer,
and drops prior candidates on a new turn or cancelled voice stream.
A whole-answer privacy/terminal-control screen refuses preview
for detected credentials, user identifiers, contact details and
unsafe output. This heuristic filter cannot guarantee that all
personal information is detected; no automatic online use is
introduced. Use `/answer-candidates-clear` or `/reset` to
erase the preview. Existing chat history/log settings are unchanged.

See [v5.16 phase 1](docs/ANSWER_CANDIDATES_V516_PHASE1.md)
and the [Answer Verification roadmap](docs/ANSWER_VERIFICATION_ROADMAP_V516.md).
This code is a stacked **draft**, awaiting Windows regression tests.


### Experimental v5.16 phase 2 — Background **Local** Evidence Worker

Once a completed Satou answer has eligible v5.16 candidate sentences, an
optional, **default-OFF** daemon worker can check whether any **already
stored local Knowledge Store** snippet appears topically/year-anchored.
This is a **read-only lexical discovery**, not an assertion that the
answer is true, false, supported by independent sources, or contradicted.
The model's answer itself is **never promoted to evidence**.

Manual opt-in requires `SATOU_ANSWER_CANDIDATES_ENABLED=true`,
`SATOU_KNOWLEDGE_ENABLED=true`, and
`SATOU_ANSWER_LOCAL_VERIFY_ENABLED=true`; it then adds:
`/answer-verify-local` to schedule up to 3 short public candidates,
`/answer-verify-status` to inspect fixed diagnostic codes and
bounded counts, and `/answer-verify-cancel` to stop pending/running jobs.
Use the **separate** default-OFF flag
`SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=true` only if you expressly
want each completed response to start that **local-only** worker.
No standing web permission, HTTP, model call, personal-memory/knowledge
write, or raw source logging is performed by this worker.

Concurrency is one daemon worker per Assistant, with up to 3 jobs
and 3 local hits per job; cancellation, full reset/discard, last-answer scoping,
read-only SQLite, a bounded SQL deadline, deduplication, and a
5-minute batch TTL are enforced. The existing unrelated
`SATOU_RESEARCH_BACKGROUND_LOCAL` flag remains reserved for
the older research queue and does **not** enable this feature.
All new flags default to false and this PR does **not** modify
the actual `.env`.

See [Phase 2 implementation and Windows tests](docs/ANSWER_VERIFICATION_V516_PHASE2.md)
and the [verification roadmap](docs/ANSWER_VERIFICATION_ROADMAP_V516.md).
Voice device testing is pending, while voice stream cancellation is
covered by automated regression tests. This is a stacked draft PR,
**not yet validated by Windows tests or merged into develop**.


### Experimental v5.16 phase 2.1 — Claim Grounding & Decomposition

`SATOU_ANSWER_GROUNDING_ENABLED=false` by default, separately gated
by `SATOU_ANSWER_CANDIDATES_ENABLED`. Once explicitly enabled,
Satou's last **completed** answer receives conservative **same-answer**
subject grounding and atomic clause decomposition. A generic label such
as "Permainan" may inherit a clearly named subject only from the
**immediately preceding sentence**; two competing names, later
sentences, vague reference, hedge language or compound predicates
that cannot be split safely are **withheld**, never filled in by an
LLM. The preview displays withheld/split counts but not withheld
source text. Model-provided subject names are **UNVERIFIED**, never
promoted to Evidence/Knowledge Store.

The existing local worker also now requires the **same stored evidence
excerpt** to contain requested platform, exact date, release/developer
predicate and any explicitly stated studio/team. Partial lexical
matches yield `SCOPE_MISMATCH_NEEDS_REVIEW`, **not** a factual
contradiction or a truth label. No HTTP, new provider call,
database writes or automatic online consent. The user's actual
`.env` remains unchanged.

See [Phase 2.1, safety and Windows tests](docs/ANSWER_VERIFICATION_V516_PHASE21.md).
Stacked draft based on v5.16 Phase 2 (PR #14). Windows validation pending.


### Experimental v5.16 Phase 2.2 — Atomic Claim Quality Guard

Optional, **default-OFF** `SATOU_ANSWER_ATOMIC_GUARD_ENABLED=false`
requires BOTH `SATOU_ANSWER_CANDIDATES_ENABLED=true` and
`SATOU_ANSWER_GROUNDING_ENABLED=true` to affect new answers.
It expands a narrowly recognized mixed claim, e.g. the local model
said *"Hollow Knight adalah sebuah game platformer yang dikembangkan
oleh Team Cherry pada tahun 1995"*, into two **UNVERIFIED** candidates:
`Hollow Knight dikembangkan oleh Team Cherry` and
`Hollow Knight dikembangkan pada tahun 1995`. The separate genre
classification is held rather than treated as verified. Unsupported
relative-clause forms are withheld; no semantic NER/LLM guessing.

The existing read-only local worker checks those two candidates
**individually** and requires a requested development year to
appear in the SAME stored evidence excerpt, never only the source
title. `POTENTIAL_LOCAL_MATCH_UNVERIFIED` remains a *lexical*
diagnostic, NOT proof; `SCOPE_MISMATCH_NEEDS_REVIEW` is not a
factual contradiction. Max five preview candidates and three
local jobs per completed answer remain unchanged.

This adds **no external search, internet consent, model calls,
SQLite writes, or changes to the real .env**. See
[Phase 2.2 details and Windows test instructions](docs/ANSWER_VERIFICATION_V516_PHASE22.md).
Stacked draft PR awaits Windows regression tests and explicit
approval before any merge.


## Satou v5.17+ — Quality-First Multi-Model Roadmap (draft branch)

Following 983 Windows regression tests (979 pass, 4 symlink skips) and
a real Qwen3.5:2b factual hallucination with an answer clipped at
128 tokens, the roadmap prioritizes improving **answer quality,
cross-model context, and safe orchestration** before autonomous
online search, UI avatars or additional tools.

Read the updated non-destructive plan:

- [v5.17+ MASTER ROADMAP — open-source gap analysis, model candidates, milestones, risks and release gates](docs/SATOU_V517_MASTER_ROADMAP.md)
- [ADR-017 — ONE Satou identity / shared context across replaceable models](docs/SATOU_ADR_017_MULTIMODEL_CONTEXT.md)
- [v5.17-A Quality Benchmark Protocol — opt-in local-only evaluation](docs/SATOU_V517_BENCHMARK_PROTOCOL.md)

An initial **26-case public synthetic seed** covers facts, reasoning,
coding, cross-topic conversation, companion style, tools and voice.
It does NOT establish any model accuracy score. Run from the repo root:

```powershell
python -m scripts.quality_benchmark

# EXPLICIT local Ollama inference only; no cloud/web or model download:
python -m scripts.quality_benchmark --run --model qwen3.5:2b --limit 10
python -m scripts.quality_benchmark --run --model qwen3.5:2b --category facts --show-answers
```

The runner never persists generated answers or personal prompts,
and only reports lexical hints as diagnostics; blind human review
is required before selecting "best" specialist models.
**21 new standalone offline tests**, target **1004 total** on Windows,
not yet validated. This branch does NOT change production routing,
personal SQLite, `.env`, cloud permissions or merged PR history.
