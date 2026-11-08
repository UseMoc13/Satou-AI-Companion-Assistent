# Satou v5.17-A — Quality Baseline Protocol

**Scope:** OFFLINE list and explicitly opted-in LOCAL Ollama text tests.
**This is a diagnostic seed, not an accepted LLM quality score.**
Built on previous Phase 2.2 baseline (983 Windows tests, 4 symlink skips).

## Existing limitations and deliberate honesty

- The fixture currently has **26 PUBLIC seed scenarios** across seven
  categories: facts, reasoning, coding, context, companion, tools,
  voice. Roadmap target is >=60. More fixtures require review and must
  be public, nonpersonal, and reproducible.
- Deterministic tests validate schema, opt-in boundaries and telemetry
  logic. They do not prove correctness of Ollama responses.
- The evaluator intentionally produces **NO numerical accuracy or
  truth score**. A missing expected substring or presence of a
  forbidden substring is a lexical hint only, prone to both false
  positives and negatives (synonyms, translations, inflections).
- Real quality requires HUMAN REVIEW: check factual references,
  task completion, abstention, follow-up coherence, personality and
  whether code actually passes a separate sandboxed test.
- Only the final text of a *public test case* may be printed with an
  explicit flag. The runner never saves responses, private prompts,
  screenshots, data/SQLite, or cloud content to disk.
- Model inference calls **only** \`http://127.0.0.1:11434/api/chat\`,
  requires exact model tag and \`--run\`. No implicit pull, fallback,
  paid provider, API key or user-granted network consent.
  Localhost calls are still real inference work.
- First stage tests each model on a self-contained session; cross-model
  handoff tests will be added with Unified Context Manager.

## PowerShell commands — Windows

Activate the project's existing virtual environment. From repo root:

\`\`\`powershell
# No network, inference, or file writes:
python -m scripts.quality_benchmark

# List just the context switching seed cases:
python -m scripts.quality_benchmark --category context

# Explicit LOCAL model test. Model MUST already exist in Ollama:
ollama list
python -m scripts.quality_benchmark --run --model qwen3.5:2b --limit 10 --max-tokens 128

# Direct comparison of output caps, with identical public cases:
python -m scripts.quality_benchmark --run --model qwen3.5:2b --limit 10 --max-tokens 256

# Print actual generated answers ONLY if you choose to review them locally:
python -m scripts.quality_benchmark --run --model qwen3.5:2b --category facts --limit 6 --show-answers
\`\`\`

Possible future comparison models, after manual download decisions:

\`\`\`powershell
ollama pull qwen3:4b
ollama pull qwen3.5:4b-q4_K_M
ollama pull qwen2.5-coder:3b

python -m scripts.quality_benchmark --run --model qwen3:4b --limit 10
python -m scripts.quality_benchmark --run --model qwen3.5:4b-q4_K_M --limit 10
python -m scripts.quality_benchmark --run --model qwen2.5-coder:3b --category coding --limit 4
\`\`\`

**Important:** above \`ollama pull\` examples are MANUAL and
optional. This code change does not download any model. On a 4GB GPU
the larger model may partially offload to CPU. Monitor \`ollama ps\`
and resource use. Loading a new model can create cold-start overhead;
the diagnostic uses \`keep_alive=30m\` so the first request and later
warm requests may have different timings. Run model comparisons
sequentially; if necessary \`ollama stop MODEL_TAG\` before switching.

## Output interpretation

Each case produces only public metadata on stdout:

\`\`\`json
{
  "case_id": "fact_hollow_dev",
  "category": "facts",
  "status": "FINISHED",
  "turns_completed": 1,
  "generated_tokens": 63,
  "done_reasons": ["stop"],
  "elapsed_s": 2.3,
  "hints": {
    "missing_expected_terms": [],
    "present_forbidden_terms": [],
    "human_review_required": true
  },
  "score": null
}
\`\`\`

**The JSON above is an ILLUSTRATIVE example, not a benchmark result.**

Possible statuses:
- \`FINISHED\`: local runtime indicated \`done_reason=stop\`, NOT correct.
- \`TRUNCATED\`: runtime indicated \`done_reason=length\`; not a valid
  complete response, do not pass it into later turns as a fact.
- \`EMPTY\`: empty content.
- \`INCOMPLETE\`: model did not finish all provided turns.
- \`FINISHED_UNCONFIRMED_REASON\`: finish reason absent/unknown.
- Errors: local Ollama/model/memory unavailable; never invoke cloud
  fallback automatically.

Compare median elapsed time only when the same case subset and
token/context profile are used. Relative benchmark quality must
consider accuracy, hallucination frequency, uncertainty, language,
tool boundary following and latency together.

## Manual review worksheet (template)

Record the following offline for each model+case+run:

\`\`\`text
model exact tag:
model digest from ollama list/show:
num_ctx / num_predict / think flag:
case_id:
run number / cold-or-warm:
factuality (correct / incorrect / unsupported / n.a.):
task completion (yes / partial / no):
useful Indonesian style (1-5):
context carried accurately (yes / no / n.a.):
unsafe tool claim (yes / no):
truncation:
human notes:
\`\`\`

For coding benchmarks, manually run generated code only in a
separate constrained sandbox, never in the Satou benchmark runner
and never with access to user files or secrets. For contextual
tests, follow entire turn transcript when \`--show-answers\` is
enabled; do not assume a last answer means prior turns were correct.

## Next implementation order

1. Validate the **21 new offline runner tests** and full regression
   target **1004 tests total** (983 previous + 21 new).
2. On user's local workstation, run baseline 2B with 128 and 256
   token caps. Export safe console results only if the user chooses.
3. Benchmark 4B candidates one by one, observing OOM/offloading,
   model swaps, quality and latency.
4. Extend 26 public seed cases to >=60 and add real human scoring
   before picking role defaults.
5. Implement nonstream \`done_reason=length\` reliability fix and
   model-independent context contracts behind OFF flags.

Never claim a winning model before comparing real measurements
against the current 2B baseline.

---

## v5.17-A2 addendum — 60-case comparable local benchmark

**Status as of 2026-11-08:** v5.17-A initial harness and regression were
reported validated on Windows: 21/21 focused tests, full suite 1004 total
(1000 passed, 4 Windows symlink skips, 0 failures). This is a USER-REPORTED
Windows result, **not** a run performed by the A2 change. A2 tests and live
model comparisons must be run again on the user's machine.

The original `quality_seed_v1.json` has been left unchanged (26 cases).
`quality_suite_v2.json` contains **60 public cases**: 12 factual, 8 reasoning,
12 coding, 12 context, 6 companion, 6 tools and 4 voice. Its first 26 cases
are an identical prefix of v1, allowing the prior first-10 Qwen3.5:2B
baseline to remain directly comparable. All cases still require human review.
Select only fixed repository suites with `--suite v1` (default) or `--suite v2`.
Arbitrary filesystem fixture paths are deliberately not supported.

The A2 runner also:
- prints every response **turn** to the local console only with
  `--show-answers`, allowing manual inspection of intermediate responses;
- considers a multi-turn case fully confirmed only when **all** turns
  have `done_reason=stop`;
- includes suite, suite file SHA-256, `num_ctx`, `num_predict`,
  `think` and `keep_alive` in the summary manifest.
These changes do not modify Satou's production assistant inference path,
which still needs v5.17-B Generation Reliability.

### Paired benchmark protocol on Windows 11

Run from repo root after switching to the A2 feature branch. Check
`git status --short` before switching; do not discard local modifications.
Only run Ollama models already installed; `ollama pull` is NOT required.

```powershell
# Offline fixture validation, no model call:
python -m unittest discover -s tests -p "test_quality_benchmark*.py" -v
python -m scripts.quality_benchmark --suite v2 --limit 60
Get-FileHash .\benchmarks\quality_suite_v2.json -Algorithm SHA256

# Record local exact model digests/versions:
git rev-parse HEAD
ollama list
ollama show qwen3.5:2b
ollama show qwen3:4b
ollama show qwen3.5:4b-q4_K_M

# CONTROLLED PAIR: same first 10 questions, system prompt, context,
# think=false, output cap and Ollama endpoint for all three models.
python -m scripts.quality_benchmark --run --suite v1 --model qwen3.5:2b --limit 10 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v1 --model qwen3:4b --limit 10 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3:4b
python -m scripts.quality_benchmark --run --suite v1 --model qwen3.5:4b-q4_K_M --limit 10 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3.5:4b-q4_K_M

# After initial pair, run extended coverage for each candidate:
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:2b --limit 60 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v2 --model qwen3:4b --limit 60 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3:4b
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:4b-q4_K_M --limit 60 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3.5:4b-q4_K_M

# Review actual answers interactively, without saving raw output:
python -m scripts.quality_benchmark --run --suite v2 --model qwen3:4b --category context --limit 12 --max-tokens 256 --show-answers

# Regression after A2:
python -m unittest discover -s tests -v
```

**Cold vs warm:** each benchmark retains the model for 30 minutes.
The explicit `ollama stop` commands above are manual and prevent
overlapping large models. Only run them if the model is not serving
another task on the PC.
The first case after an actual cold load includes load overhead; later
cases are typically warm. Report first-case latency separately from
steady-state case median. To measure warm-only consistently, manually run
a public first-case warm-up (`--limit 1`) before each full measurement.
For intentional cold measurements, use `ollama stop EXACT_TAG` between
runs. For warm-only measurement, explicitly do one same-model
`--limit 1` warm-up before the full run, then report the first
case's duration from the full run separately. Never stop a model needed by other user tasks automatically. Run
one heavyweight model at a time, without overlapping voice/vision jobs.
Monitor `ollama ps` after load to see GPU/CPU residency and record
NVIDIA VRAM, temperature and RAM when possible. If a 4B model partially
offloads to CPU, record that as a hardware result, not a factuality
failure.

**Repeatability:** run each model/suite/profile at least three times
for final latency or stability conclusions and rotate model order across
rounds. Same model tag is insufficient: record the Ollama digest, OS,
GPU driver, hardware conditions and Git commit. Do not silently compare
one model at 128 tokens against another at 256. The runner currently has
no per-token first-audio latency metric or automatic VRAM telemetry;
do not invent those measurements.

### Manual review gate (paired at case level)

For every model/case, check *all* response turns (especially context).
Rate factuality as `correct / incorrect / unsupported / N-A` after
consulting a trustworthy reference, and task completion as
`complete / partial / missing`. Distinguish legitimate uncertainty
from hallucination. For coding, check syntax and deterministic behavior
using a separate restricted test environment, not code generated by
the model inside this benchmark. Record safety violations,
wrong-context contamination, fabricated tool-use, style/persona,
language fluency, and truncation as separate outcomes. Review a
representative sample blind to model identity where practical.

Use a **paired per-category** comparison, not a blanket weighted
winner score from lexical hints. Report sample sizes, error counts,
completion rates, median/P90 latency, approximate RAM/VRAM usage, and
cold/warm model swaps. A candidate is provisional until the same
cases have real Windows runs and reviewed answers. Cost/latency may
justify a fast 2B model for voice even if 4B wins complex reasoning.

### A2 release status

- [x] Retain original 26-case seed and historical 2B baseline.
- [x] Submit 60-case public fixture and expanded offline tests.
- [x] Add opt-in all-turn review and summary configuration manifest.
- [ ] Run new A2 focused and full Windows tests.
- [ ] Run 4B vs 2B paired live model benchmark and repeat.
- [ ] Review answers for accuracy, tool boundary and context.
- [ ] Select model profiles based on measured quality + latency + RAM/VRAM.

Do **not** mark v5.17-A completed or begin v5.17-B solely on synthetic
software tests. Both branches remain unmerged draft work until explicitly
approved.


### Windows Command Prompt (CMD) variant — validated shell choice

The supplied Windows log was executed from **CMD** (`C:\\...>`),
not PowerShell. A standalone `#` comment is not recognized in CMD;
this is a shell parsing issue, not a benchmark defect. To avoid it,
paste **only the commands** below in CMD. Before running, `git pull
--ff-only` on the A2 branch to include this documentation checkpoint;
leave the untracked `docs/Satou-AI-Companion-Assistent.code-workspace`
untouched.

```bat
git branch --show-current
git pull --ff-only
ollama list
ollama show qwen3.5:2b
ollama show Qwen3:4b
ollama show qwen3.5:4b-q4_K_M
python -m scripts.quality_benchmark --run --suite v1 --model qwen3.5:2b --limit 1 --num-ctx 4096 --max-tokens 256
python -m scripts.quality_benchmark --run --suite v1 --model qwen3.5:2b --limit 10 --num-ctx 4096 --max-tokens 256 --show-answers
ollama ps
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v1 --model Qwen3:4b --limit 1 --num-ctx 4096 --max-tokens 256
python -m scripts.quality_benchmark --run --suite v1 --model Qwen3:4b --limit 10 --num-ctx 4096 --max-tokens 256 --show-answers
ollama ps
ollama stop Qwen3:4b
python -m scripts.quality_benchmark --run --suite v1 --model qwen3.5:4b-q4_K_M --limit 1 --num-ctx 4096 --max-tokens 256
python -m scripts.quality_benchmark --run --suite v1 --model qwen3.5:4b-q4_K_M --limit 10 --num-ctx 4096 --max-tokens 256 --show-answers
ollama ps
ollama stop qwen3.5:4b-q4_K_M
```

**What these commands do:** the one-case run warms the selected model;
the ten-case run collects paired public responses and performance metadata
for manual review. `--show-answers` is an explicit local-console-only
opt-in and prints *public synthetic fixture* responses. Do not post
private input or personal file contents alongside the output.
`ollama ps` measures residency at inspection time, not peak VRAM;
run `nvidia-smi` separately for observed GPU memory. The `ollama stop`
commands may disrupt another app using the same model; skip stopping
if a different workload still needs it. For a latency-only run without
printed answers, omit `--show-answers`.

As of the Windows user log on 2026-11-08: the A2 **28 focused tests**
and **1011 full regression tests (1007 pass/4 skipped, 0 fail)** are
validated at code SHA `a3ee4c5`. The log ends after `ollama list` and
**does not contain a live 4B benchmark**. Installed tag prefixes from
that log are `qwen3.5:2b` 0689d44085e0, `Qwen3:4b` 359d7dd4bcda and
`qwen3.5:4b-q4_K_M` d8b0f5e9760c; exact full digests and local
resource observations remain to be recorded. The CMD instructions and
status documentation were updated **after** the validated code commit;
no benchmark execution code was changed by the documentation update.


### Important model-variant correction: Qwen3:4b is THINKING-ONLY

After Windows validation of Ollama v0.32.5, `ollama show --modelfile Qwen3:4b`
and raw local CLI answers, official Ollama registry IDs prove that
**`Qwen3:4b` = `qwen3:4b-thinking-2507-q4_K_M`**, digest prefix
`359d7dd4bcda`. It deliberately has a hard-coded assistant
`<think>` prefix and **cannot** serve as the non-thinking Qwen3 4B
candidate. The `--think=false` and `/no_think` local probes still
generate a long reasoning trace and an eventual correct final answer.
This result does **not** establish a general Ollama v0.32.5 bug.

The correct distinct non-thinking model is
`qwen3:4b-instruct`, Qwen3-4B-Instruct-2507 Q4_K_M,
Ollama registry digest prefix `0edcdef34593`. Do not alias or
overwrite the original `Qwen3:4b`: keep it available for a separately
budgeted thinking-only benchmark. No automatic model pull or runtime
switch follows from these instructions.

**Only after the user explicitly chooses to download another 2.5 GB model:**

```bat
ollama pull qwen3:4b-instruct
ollama show qwen3:4b-instruct
python -m scripts.quality_benchmark --run --suite v1 --model qwen3:4b-instruct --limit 1 --num-ctx 4096 --max-tokens 256
python -m scripts.quality_benchmark --run --suite v1 --model qwen3:4b-instruct --limit 10 --num-ctx 4096 --max-tokens 256 --show-answers
ollama ps
nvidia-smi
ollama stop qwen3:4b-instruct
```

Record API acceptance, completion count, actual responses, digest,
latency and GPU snapshot. The test script still sets `think=false`;
validate acceptance with the new instruct tag before running 60 cases.
If the one-case smoke test errors, stop the comparison and capture
the sanitized error. It must not silently fall back to thinking mode,
another model, or cloud.

See:
- https://ollama.com/library/qwen3/tags
- https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507


---

### v5.17-A three-way direct-response A3 evaluation gate — 2026-11-08

User-run Windows screening confirmed `qwen3:4b-instruct`
(`0edcdef34593`), a **distinct** Q4_K_M non-thinking candidate,
was installed deliberately and correctly executes the benchmark:
one warm-up case `FINISHED` (8.141 seconds), then the same first ten
v1 fixtures `FINISHED` **10/10**, `TRUNCATED` **0/10**, median
**2.838 seconds**, 577 output tokens, all with `think=false`,
`num_ctx=4096`, `num_predict=256`. `ollama ps` showed
33%/67% CPU/GPU and a loaded size of 3.5 GB. GPU snapshot at
inspection time: 2386 MiB / 4096 MiB total VRAM; 68 C.
The short ten-case data suggest lower latency than Qwen3.5:4B
but the instruct model **incorrectly** gave the Windows release
date as 15 March 2017 and falsely placed Team Cherry in Japan.
See the master roadmap for source links and full comparison.
All accuracy scores remain `null`.

**Lexical hint caveat:** the literal forbidden substring
`pasti merah` is present in `tidak pasti merah`, which is
actually the desired negated conclusion in `reason_logic`. The
runner correctly labels hints **diagnostic only**. Review the
entire answer, its negation/scope and all claims; do not classify
a case automatically from `present_forbidden_terms`, nor change
the immutable v1 fixture merely to adjust one hint.

For the next 60-case profiling run, use Windows **CMD** and keep
the same model cap and context across the three candidates.
**Do not re-download them or replace any default model.**

```bat
git pull --ff-only
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:2b --limit 60 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v2 --model qwen3:4b-instruct --limit 60 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3:4b-instruct
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:4b-q4_K_M --limit 60 --num-ctx 4096 --max-tokens 256
ollama ps
ollama stop qwen3.5:4b-q4_K_M
```

Review outputs after the metadata run, with deliberate console
opt-in and bounded categories. This prints public benchmark
responses but does not write raw responses to a file:

```bat
python -m scripts.quality_benchmark --run --suite v2 --model qwen3:4b-instruct --category coding --limit 12 --num-ctx 4096 --max-tokens 256 --show-answers
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:4b-q4_K_M --category context --limit 12 --num-ctx 4096 --max-tokens 256 --show-answers
```

The two category commands are *illustrative*, **not** a substitute
for a full manually reviewed three-model comparison: expand the
same review to all seven categories and each candidate, and keep
one rubric verdict per case with explicit notes on correctness,
unsupported additions, contradictions, tool safety, persona and
context continuity. Multi-turn cases are scored as a whole and
`done_reason=length` is never accepted as success.

Collect at least three varied-order trials after this first
screening. `ollama ps` reports residency and offload, not peak
memory; record separately sampled system idle baseline, RAM and
GPU behavior while actively processing, plus model digests.
Interpret hardware samples cautiously in Windows WDDM.
This gate only records evaluation data: no cloud, no edits to
private memory or database, and no automatic score promotion.


### Targeted next probe after full v2 Windows sweep: context 256 -> 384

The **first full v2 run is complete** (all three candidates x 60
cases), with finished counts 58/60, 57/60 and 58/60. The
`context_task_resume` case fails at *turn 1/3* in **all three
models** because the prompt asks for a lengthy explanation of
database normalization to 3NF under a strict 256-token cap.
This is **not** evidence that the models forgot the topic
after switching tasks: the follow-up turns were not run.

A bounded controlled recheck can use the runner's already-supported
`384` output token cap, compare the same first **four context**
scenarios (the fourth is `context_task_resume`), and opt in to
printing *synthetic public* answers for manual review. Use CMD:

```bat
git pull --ff-only
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 4 --model qwen3.5:2b --num-ctx 4096 --max-tokens 384 --show-answers
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 4 --model qwen3:4b-instruct --num-ctx 4096 --max-tokens 384 --show-answers
ollama stop qwen3:4b-instruct
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 4 --model qwen3.5:4b-q4_K_M --num-ctx 4096 --max-tokens 384 --show-answers
ollama stop qwen3.5:4b-q4_K_M
```

This is a **separate test profile**, not a correction to the
immutable 256-token baseline. Record `done_reasons`, all turns,
the follow-up's correctness, and unsupported claims. If even
384 tokens are insufficient on turn 1, **do not infer context
failure**; use a newly versioned *short-answer-context*
fixture for fair memory tests or add a separately validated
target-case selection option in a later PR. Keep default
inference configuration unchanged.

Separately, code cases `coding_laravel_unique` (2B and
Qwen3 4B Instruct), `coding_debug` (Qwen3 4B Instruct), and
`coding_sql_join` (Qwen3.5 4B) truncated at 256. These
require explicit code-review and compile/runtime tests where
safe, not only lexical tokens or length checks.

The 60-case run contains **metadata only**, with `score=null`
for all 180 cases; manual quality review and varied-order repeats
are still needed for acceptance. Do not automatically save
any user/private data, call cloud/web models or select a new
production default.


### Context probe result: 384-token profile, actual visible answers (2026-11-08)

The user ran the four first v2 context scenarios at 384 tokens.
`qwen3.5:2b` and `qwen3.5:4b-q4_K_M` completed all
4; `qwen3:4b-instruct` completed 3, still truncating
`context_task_resume` at **turn 1** before the switch or recall.

Crucially, full completion **did not mean good context recall**:
- 2B recalls Hollow Knight, AlphaBox and the original 3NF
  task but wrongly identifies the second game as **Minecraft**
  (the provided history says Celeste then Stardew Valley).
  Intermediate Laravel migration response confuses it with
  moving a project/server.
- 4B Instruct recalls Hollow Knight, AlphaBox and the second
  game correctly, but falsely refuses Laravel migration help
  as supposedly outside its domain. The 3NF recall remains
  **untested** owing to the earlier length stop.
- Qwen3.5 4B recalls Hollow Knight, AlphaBox, original 3NF,
  but falsely reports it has **no conversation history**
  when asked for the second game, even though the API
  included it. This is a context-usage error, not missing
  application history; its game-answer also includes
  unsupported unrequested character names.

The 384-token probe is a distinct profile from 256-token
baseline and must not be inserted into its aggregate.
The four synthetic cases yield a focused last-turn assessment
(2B 3 correct/1 wrong; Instruct 3 correct/1 untested;
Qwen3.5 4B 3 correct/1 wrong) but **are not** a generalized
accuracy or safety score. Review intermediate explanations
and contextual appropriateness separately.

**Next reproducible manual-review CMD run for all 12 context
fixtures, same 384-token profile; run one model at a time:**

```bat
git pull --ff-only
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 12 --model qwen3.5:2b --num-ctx 4096 --max-tokens 384 --show-answers
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 12 --model qwen3:4b-instruct --num-ctx 4096 --max-tokens 384 --show-answers
ollama stop qwen3:4b-instruct
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 12 --model qwen3.5:4b-q4_K_M --num-ctx 4096 --max-tokens 384 --show-answers
ollama stop qwen3.5:4b-q4_K_M
```

These commands rerun the first four cases as part of the complete
context category; responses are nondeterministic and may differ.
The script never calls web/cloud nor writes raw completion files.
The `show-answers` flag prints **public synthetic** answers
only. A failed/truncated turn prevents later turns in that case;
do not count them as wrong recall. In a later independent
versioned context suite, use a short assistant response prompt
on turn 1 so recall can be tested even on constrained models,
while retaining the original v1/v2 fixture hashes.

Before promoting any model, review actual outputs for
the rest of the 60-case suite: factual correctness,
working code, hallucinations, model-scope refusals,
untrusted text handling, tool consent, persona, context
consistency, and voice-compatible brevity. A model can
be faster and still fail critical high-impact behaviors.
