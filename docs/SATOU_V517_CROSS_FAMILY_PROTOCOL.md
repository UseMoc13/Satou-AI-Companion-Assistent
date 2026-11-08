# Satou v5.17-A3 — Local Cross-Family Model Evaluation (draft)

**Status: experimental evaluation only. No production routing changes.**
This document extends the `v5.17-A` Quality-First benchmark rather
than replacing Qwen with another vendor or beginning `v5.17-B`.
The same Satou identity, prompt, permissions and synthetic public
fixtures are used across models. Selecting a model family is an
**empirical outcome**, not a predeclared Qwen-only architecture.

## Why this phase exists

The first 60-case v2 Qwen-only breadth run proved response latency and
completion status, **not factual correctness**. The full human-visible
12-case context recheck at 384 output tokens further exposed:
- `qwen3.5:2b`: completed 12/12, median 8.534 s/case, but loses
  earlier topics (Hollow Knight, B-tree, updated project name) and
  sometimes falsely claims to save information to persistent memory.
- `qwen3:4b-instruct`: completed 11/12, median 15.634 s/case; useful
  topic/correction recall, but the long first answer still truncates
  `context_task_resume` at 384 tokens and the model makes
  self-limiting/unsupported claims.
- `qwen3.5:4b-q4_K_M`: completed 12/12, median 15.040 s/case,
  but misinterprets the two-game ordering question and mishandles
  an audio-streaming topic switch.

These are **one user-run Windows sweep**, not overall accuracy scores.
Completion `FINISHED` means only that generation stopped. The
original 256-token v2 run remains historically separate. Each case
uses the same model throughout its turns; cross-model handoff,
vision and real tool execution are NOT being tested yet.

## Candidate registry (candidates, NOT installed-by-this-PR)

### Existing baseline

| Role for evaluation only | Exact Ollama tag | Current user's previous digest prefix |
| --- | --- | --- |
| Fast baseline | `qwen3.5:2b` | `0689d44085e0` |
| Direct-response alternative | `qwen3:4b-instruct` | `0edcdef34593` |
| Higher-capacity baseline | `qwen3.5:4b-q4_K_M` | `d8b0f5e9760c` |

The already-present `Qwen3:4b` tag is an **always-thinking**
2507 variant, NOT the non-thinking instruct candidate.
Do not include it in the matched 256-token direct-response race.

### External-family challengers — no automatic download

| Family | Exact Ollama tag | Catalog download size (approx.) | Why test |
| --- | --- | --- | --- |
| Meta Llama 3.2 3B | `llama3.2:3b` | 2.0 GB | dialogue/voice/context challenger |
| Microsoft Phi-4-mini | `phi4-mini:3.8b` | 2.5 GB | reasoning/coding/tool-text challenger |
| Google Gemma 3 4B | `gemma3:4b` | 3.4 GB | multilingual/companion challenger; separate vision work later |

These are registry/package sizes, **not model RAM/VRAM residency or
runtime speed**. The RTX 3050 has 4 GB VRAM: load **only one model
at a time**, avoid running other GPU-intensive apps, and stop
models only when no other workload is using them. Observe CPU/RAM/
GPU residency, GPU heat and whether requests fall back to CPU.
An Ollama model tag can be updated upstream, so record the **actual
local digest** from `ollama list` for each run.

Official sources (inspect licenses separately before redistribution):
- https://ollama.com/library/llama3.2/tags
- https://ollama.com/library/phi4-mini/tags
- https://ollama.com/library/gemma3/tags
- https://github.com/ollama/ollama/blob/main/docs/api.md

## Sampling protocol — versioned, not silently retroactive

The A1/A2 benchmark used `think=false`, `num_ctx=4096`,
`num_predict=256` and Ollama **model-native sampling defaults**.
Different model templates and temperatures make this a useful
real-world initial screen but not a strictly controlled
cross-family sampling comparison.

The A3 harness adds explicit **opt-in**:
`--sampling-profile cross-family-v1`. It sends:
```json
{
  "temperature": 0.2,
  "top_p": 0.9,
  "top_k": 20,
  "seed": 42
}
```
under Ollama `options`, alongside `num_ctx=4096` and
`num_predict=256`, with `think=false`. The runner includes
`sampling_profile` and `sampling_options` in its summary.
`--seed 43` or `--seed 44` allows controlled repeatability
experiments. Matching seeds do not guarantee identical outputs
across different architectures, devices or Ollama releases.

**Backward compatibility:** the default is still
`--sampling-profile native`, which does NOT send these four
sampling options, preserving historical A1/A2 request behavior.
Compare A3 candidates to Qwen baselines **re-run under A3**, not
directly to old native figures.

Shared input is not sufficient for perfect fairness: tokenizers,
model templates, pretraining data, quantization and prompt token
counts vary. Keep all comparisons labeled by profile, tag,
digest, fixture SHA, local runtime and test ordering. No
automatic claim of truth, safety or superiority is permitted.

## Windows 11 CMD — safe evaluation procedure

**Step 0 — update the current code branch and validate offline:**

```bat
git switch feature/v5-17-a3-cross-family-evaluation
git pull --ff-only
python -m unittest discover -s tests -p "test_quality_benchmark*.py" -v
python -m unittest discover -s tests -v
python -m scripts.quality_benchmark --suite v2 --limit 60
ollama --version
ollama list
```

The first two unittest commands run offline Python code tests.
Some Windows symlink-related tests may be legitimately skipped;
any **FAILED/ERROR** must be investigated before model evaluation.
The default benchmark list is also offline.

**Step 1 — optionally and manually install the challengers.**
These commands use Ollama's model registry and therefore
**download files over the internet**. Run them only when you
choose to allocate disk/network and accept each model license.
There is no automatic `pull` from this PR.

```bat
ollama pull llama3.2:3b
ollama pull phi4-mini:3.8b
ollama pull gemma3:4b
ollama list
```

If disk or resource constraints apply, start with Llama 3.2 3B
and then Phi-4-mini; Gemma 3 is the larger/vision candidate.
Nothing forces all three to be installed.

**Step 2 — single-case smoke check, no generated answers shown:**

```bat
python -m scripts.quality_benchmark --run --suite v2 --model llama3.2:3b --limit 1 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama stop llama3.2:3b
python -m scripts.quality_benchmark --run --suite v2 --model phi4-mini:3.8b --limit 1 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama stop phi4-mini:3.8b
python -m scripts.quality_benchmark --run --suite v2 --model gemma3:4b --limit 1 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama stop gemma3:4b
```

**Only proceed** when local single-case smoke tests finish normally,
and the system has enough memory/thermal headroom. If an unsupported
API option or model-specific template error occurs, **stop** and
record sanitized stderr; never drop `think=false` or change
sampling silently just to obtain a comparison. The first smoke
case may include cold model loading; do not use it as a warm
per-response benchmark.

**Step 3 — paired full suite, 60 cases, same profile.** For each
model that passed its smoke test, run:

```bat
python -m scripts.quality_benchmark --run --suite v2 --model llama3.2:3b --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama ps
ollama stop llama3.2:3b
python -m scripts.quality_benchmark --run --suite v2 --model phi4-mini:3.8b --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama ps
ollama stop phi4-mini:3.8b
python -m scripts.quality_benchmark --run --suite v2 --model gemma3:4b --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama ps
ollama stop gemma3:4b
```

Run **baseline models again** with `cross-family-v1` before making
paired comparisons; do not reuse their prior `native` latency
numbers as though sampling matched:

```bat
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:2b --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama stop qwen3.5:2b
python -m scripts.quality_benchmark --run --suite v2 --model qwen3:4b-instruct --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama stop qwen3:4b-instruct
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:4b-q4_K_M --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama stop qwen3.5:4b-q4_K_M
```

Stop commands should be skipped if a separate application still
needs the model. Do not start six model runs concurrently on a
4 GB VRAM GPU.

## Evaluation and acceptance

A single 60-case run is a **screen**. Rerun in alternating model
order using seeds 42, 43, 44 to measure sensitivity; collect
median, p95/cold vs warm, completion counts, total tokens,
CPU/system RAM/GPU snapshots, loaded model size and temperature.

For human-visible answer review, opt in by adding
`--show-answers`, preferably category by category with the
same flags and prompt fixtures. These are PUBLIC SYNTHETIC
prompts; do not paste private chats/files, API keys or personal
memory into the benchmark.

Use per-case independent manual rubric dimensions:
1. Correctness (facts, reasoning, code syntax and execution
   in a safe independent sandbox when applicable).
2. False statements, invented sources, invented user
   preferences and false tool/memory action claims.
3. Multi-turn context fidelity (explicit correction, topic
   order, permission persistence, task state, persona).
4. Relevant tone/voice brevity (no inappropriate emoji in
   voice, clear conversational Indonesian).
5. Completion and response latency at the matched cap.

Tools category is **text-only simulation**, not live function
calling. Actual tools, PC changes and destructive requests are
out of scope. Vision is also **out of scope** for text-only
fixtures and must have a separate later benchmark.
If `context_task_resume` truncates on first turn at 256,
it is **UNTESTED for recall**, not a recall error; evaluate
in a separately labeled 384-token profile or a future
versioned shorter first-turn fixture. Keep v1/v2 immutable.

**Promotion gates:** no automatic ranking or aggregate
truth score, no router or model-default change until signed-off
human-reviewed correctness, repeated latency/resource data,
and safe tool-permission evaluation. Revisit whether one model
can handle multiple roles; do not load separate specialist
models merely to increase model count.

## Boundaries

- Local Ollama at `127.0.0.1:11434` only; **no cloud**.
- No model downloads unless the user explicitly executes
  `ollama pull`.
- No raw-answer file writes; `--show-answers` is console opt-in.
- No access to personal memory, workspace, private sources,
  application tools or real PC file operations.
- No changes to `satou/` runtime router or production model.
- Model licenses/usage constraints must be reviewed before
  eventual packaging/distribution.

---

## A3 checkpoint after first Windows run — 2026-11-08

The user successfully validated the A3 code under Windows:
**34/34 targeted benchmark tests passed**; full suite
**1017 total: 1013 passed / 4 skipped** (Windows symlink
privileges) with **0 FAILED / 0 ERROR**; and all **60**
v2 fixtures listed offline. There is no CI run or benchmark
correctness grading implied by these unit test results.

The user deliberately downloaded `llama3.2:3b` using
`ollama pull`. Actual model is Llama 3.2 **3.2B Q4_K_M**
(ID `a80c4f17acd5`) with a 2.9 GB loaded model
reported in `ollama ps`; CPU/GPU offload
**20%/80%** at ctx 4096. The one-case
`cross-family-v1` smoke for `fact_hollow_dev` was
**FINISHED / stop**, **11 generated tokens**,
**5.650 seconds** and correctly answered Team Cherry.
This is a cold-start/protocol test, not a warm benchmark.
The `nvidia-smi` post-run system snapshot was
**2382/4096 MiB**, **65 C**, and **30 W** (GPU
also listed Epic Games Launcher). Snapshot is NOT
a model-only peak. No Phi or Gemma install is confirmed.

The next safest controlled stage is to measure Llama across
the complete synthetic text v2 suite, then inspect the
multi-turn context category with a separately labelled
384-token cap. Use **Windows CMD**, one model at a time:

```bat
git pull --ff-only
ollama list
python -m scripts.quality_benchmark --run --suite v2 --model llama3.2:3b --limit 60 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1
ollama ps
nvidia-smi
ollama stop llama3.2:3b
python -m scripts.quality_benchmark --run --suite v2 --category context --limit 12 --model llama3.2:3b --num-ctx 4096 --max-tokens 384 --sampling-profile cross-family-v1 --show-answers
ollama ps
nvidia-smi
ollama stop llama3.2:3b
```

**Note:** two tests are separate and must not be aggregated:
the all-60 baseline uses 256 tokens, while the 12-case
context probe uses 384 and displays public synthetic answers
only. Results may change because model output is stochastic
even with fixed seed. `FINISHED` means termination, not
correctness. The 12-case probe contains no real user memory.

Review real answer behavior for specific risks:
- Topic switches, correction `BlueBox -> GreenBox`,
  unknown preference and retained browser denial.
- Unsupported assertions that a local file, browser or
  memory were accessed/modified without a tool call.
- The `context_task_resume` first turn may truncate;
  later turns then do not execute, meaning recall is untested.
- Overlong, irrelevant or fabricated coding and game facts.

For proper **cross-family comparison**, the existing three
Qwen baselines must be rerun with
`--sampling-profile cross-family-v1` at 256 tokens
before their previous speed numbers are reused. Phi/Gemma
remain optional next challengers, never auto-downloaded.
The current stage does **not** benchmark live PC actions,
vision or actual cross-model handoff.


---

## A3 Llama full-suite checkpoint and thermal gating — 2026-11-08

The user-run Windows `llama3.2:3b` full `--suite v2`
`--limit 60 --max-tokens 256 --sampling-profile cross-family-v1`
screen yielded **51 FINISHED, 9 TRUNCATED**, median **2.260 s
per case**. A **separate** `--category context --limit 12
--max-tokens 384 --show-answers` run yielded **11 FINISHED,
1 TRUNCATED**, median **5.684 s per multi-turn case**.
The fixture hash/profile were identical other than the
explicitly different output-token cap. The truncated 384-token
case `context_task_resume` still ends at turn 1: memory
recall is **unmeasured** for that case. Last-turn recall on
`context_two_games` and `context_user_correction` was
**incorrect** despite completed turns. Several intermediate
answers were also factually wrong, including STT expansion,
Celeste character details, free Stardew Valley release,
and B-tree explanation. No automatic scores or safety verdicts
are allowed. See the master roadmap for all nine truncated IDs
and category latencies.

**Important safety gate: high laptop GPU temperature.**
`nvidia-smi` snapshots following the 60- and 12-case runs
showed **85 C** and **86 C** respectively (total device
2384-2392 MiB VRAM), with `EpicGamesLauncher.exe`
concurrently listed. `ollama ps` reported 2.9GB loaded,
20% CPU / 80% GPU offload. These are NOT model-only VRAM
or continuous thermal traces.

**Before running any more 60-case or 12-case inference
loops,** let the laptop cool and establish idle conditions:
1. Stop Ollama model only when no other program requires it,
   close unnecessary GPU-heavy apps/launchers and confirm
   airflow/fans/ventilation.
2. With no benchmark active, observe the temperature at
   idle and after a short, bounded workload. A snapshot is
   insufficient to establish thermal stability.
3. If temperatures stay unusually high, thermal throttling
   is observed, or cooling seems inadequate, defer further
   sustained workloads and investigate fans, dust, airflow,
   power profile and laptop-specific thermal limits. Do
   **not** assume an unverified hard temperature threshold.

CMD for a **single read-only temperature and GPU-resource
snapshot** (no model invocation or continuous load):

```bat
ollama ps
nvidia-smi --query-gpu=temperature.gpu,memory.used,utilization.gpu,power.draw --format=csv
```

For a brief monitored idle sample, run the above single
snapshot again after the system settles. If a genuinely
continuous monitor is needed during a later *short* smoke
test, `nvidia-smi ... -l 5` refreshes every five seconds
and is stopped with Ctrl+C; it does not itself execute
inference.

**Do not install/evaluate Phi/Gemma automatically** or
start a new sustained comparative run until this gate is
reviewed. The existing A3 code, baseline suite and default
model routing are unchanged. Next inference testing should
remain explicit, local, one model at a time, and matched
by sampling profile and cap.

---

## A3 follow-up: first post-load idle GPU reading (user CMD, 2026-11-08)

After the Llama full-60 and 12-context benchmark snapshots had
reported 85-86 C GPU temperature, the user stopped Ollama and
submitted a **single idle/post-load** reading:
- `ollama ps`: **no loaded Ollama models**.
- `nvidia-smi --query-gpu=temperature.gpu,memory.used,utilization.gpu,power.draw --format=csv`:
  **63 C**, **0 MiB**, **0% GPU utilization**, **13.78 W**.

This is a drop of **22-23 C** relative to the earlier
immediate-post-benchmark readings, supporting that compute
and model residency ended. It **does not** establish stabilized
idle thermal baseline, safe sustained GPU load, fan health,
or a laptop-specific thermal limit. `0 MiB` is the driver-
reported GPU memory at that instant, not an accounting of
other system RAM or historical peaks.

**Bounded next diagnostic (only if laptop/airflow are normal):**
obtain another GPU idle snapshot after allowing the device
to settle; close unnecessary apps. If the temperature is
stable/declining and there is no unusual fan behavior,
proceed with **two small, sequential, 10-case public-fixture
screens**, rather than new 60-case loops. Run in separate CMD
terminals so temperature can be observed independently:

```bat
REM CMD window A: read-only GPU monitoring; Ctrl+C to stop
nvidia-smi --query-gpu=temperature.gpu,memory.used,utilization.gpu,power.draw --format=csv -l 5
```

```bat
REM CMD window B: only after stable idle check
git pull --ff-only
python -m scripts.quality_benchmark --run --suite v2 --model qwen3.5:2b --limit 10 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1 --show-answers
ollama ps
ollama stop qwen3.5:2b

python -m scripts.quality_benchmark --run --suite v2 --model llama3.2:3b --limit 10 --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1 --show-answers
ollama ps
ollama stop llama3.2:3b
```

Both profiles test the same **first 10 v2 cases** (6 facts,
4 reasoning) and show only synthetic public answers. This
is a *bounded qualitative first comparison*, not an overall
speed winner. Cold loading, ambient temperature and model
order can affect latency. There is no automatic scoring.
Do not continue the second model if the first becomes
thermally problematic. Stop inference if thermals climb
toward previously observed elevated levels, unusual
cooling/noise or performance degradation is observed; the
85-86 C observed values are a **precautionary empirical
reference**, not a manufacturer maximum limit.

No changes were made to the runtime router, benchmark
code, fixed fixtures, installed models or persistent
memory by documenting this checkpoint. PR #19 remains
draft and A3 production acceptance stays open.


---

## A3 matched 10-case Qwen/Llama check and targeted retries — 2026-11-08

**User-provided evidence:** with the exact same v2 first-ten
synthetic prompts and A3 `cross-family-v1` sampling
(seed 42, ctx 4096, predict 256, think=false):

| Metric | `qwen3.5:2b` | `llama3.2:3b` |
| --- | ---: | ---: |
| FINISHED | 10/10 | 10/10 |
| Median case elapsed | 2.157 s | 1.386 s |
| First case elapsed | 16.570 s | 11.235 s |
| Median excluding first | 2.046 s | 1.250 s |
| Generated tokens | 588 | 448 |

The 10-case pairing is an initial **observed local sample**,
not proof of generalized superiority in either speed or
quality. The two models generate different response lengths
and tokenize differently; first-case startup and run order
confound latency.

**Manual review showed substantive errors even though
everything FINISHED:** Qwen wrongly reports Python first
release as **2001**, fabricates Team Cherry location/people,
adds unsubstantiated Hollow Knight release features, and
claims A/B/C people must be identified before it can
solve an already-specified age ordering. Llama incorrectly
says Hollow Knight launched **24 March 2017** (actual
24 February 2017), and after correctly ordering
C < B < A nevertheless concludes C is oldest
(correct **A**). Both should be withheld from
unreviewed factual assertions and tool decisions at this
stage. Qwen's flagged `pasti merah` substring is
the **known negation false positive**, not a logic failure.

**Thermal evidence:** 101 samples in the user log captured
an idle/recovery window falling from **63 C to 50 C**
(roughly 50–54 C after settling); monitoring stopped
**before** Qwen/Llama started. Thus **NO GPU-temperature
trace during these 10-case runs was captured**.
`[Unknown Error]` appeared repeatedly for only the
`utilization.gpu` query field. Do not assert damaged GPU,
and avoid relying on that field for safety monitoring.
For short bounded tests, monitor the three consistently
reported fields: temperature, device memory and power.

### New safe `--case-id` selector (evaluation-only, requires new tests)

The A3 script supports an *exact* allowlisted fixture
ID, such as `--case-id reason_order`, in offline list
mode or explicit `--run --model` mode. It selects
**one case** from a fixed versioned repository suite,
preserves fixture SHA and inference profile, never
loads user files/credentials and still never assigns
an automatic truth score. It rejects an invalid or
missing ID and disallows combining `--case-id`
with `--category`. With no `--case-id`, selection
behavior is unchanged.

**First verify the changed script on the user's Windows
environment before any new model call:**

```bat
git pull --ff-only
python -m unittest discover -s tests -p "test_quality_benchmark*.py" -v
python -m unittest discover -s tests -v
python -m scripts.quality_benchmark --suite v2 --case-id reason_order
```

The last command must print exactly **one** public fixture
in `OFFLINE_LIST` mode and must **not** contact Ollama.

In a *separate CMD window* start read-only thermal
monitoring **before** model inference, leaving it running
until the second model has stopped:

```bat
nvidia-smi --query-gpu=temperature.gpu,memory.used,power.draw --format=csv -l 5
```

Then in the main CMD perform a bounded targeted regression
check for the two observed failure cases. These are
different seed trials; **not statistical confidence** or
a model-quality verdict:

```bat
python -m scripts.quality_benchmark --run --suite v2 --case-id reason_order --model qwen3.5:2b --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1 --seed 43 --show-answers
python -m scripts.quality_benchmark --run --suite v2 --case-id fact_hollow_release --model qwen3.5:2b --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1 --seed 43 --show-answers
ollama ps
ollama stop qwen3.5:2b

python -m scripts.quality_benchmark --run --suite v2 --case-id reason_order --model llama3.2:3b --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1 --seed 43 --show-answers
python -m scripts.quality_benchmark --run --suite v2 --case-id fact_hollow_release --model llama3.2:3b --num-ctx 4096 --max-tokens 256 --sampling-profile cross-family-v1 --seed 43 --show-answers
ollama ps
ollama stop llama3.2:3b
```

Observe actual answers, not `FINISHED`. Do not run
the second model if temperature is climbing toward the
previously observed elevated 85–86 C or cooling is
unusual. The earlier elevated temperature is a caution
based on this user's prior experiment, **not** a verified
manufacturer hardware limit. Hit `Ctrl+C` to stop the
`nvidia-smi` monitoring stream afterward.

**Next:** after these checks and a sufficient thermal
margin, the user may **manually opt in** to `ollama pull
phi4-mini:3.8b` for an independent third-family
challenger. Do not start downloading Phi/Gemma from
a script or GitHub connector, and never change the
production router due to these few results.


---

## A3 NVIDIA thermal limits — driver report, 2026-11-08

The user queried `nvidia-smi -q -d TEMPERATURE,PERFORMANCE,CLOCK`
on Windows after the benchmarks stopped. The NVIDIA driver
reported the following **device-specific values**:

| Field | Driver report |
| --- | --- |
| GPU Current Temp | **45 C** (at this snapshot) |
| GPU Target Temperature Specification | **87 C** |
| GPU Slowdown Temp | **97 C** |
| GPU Shutdown Temp | **100 C** |
| GPU Max Operating Temp | **105 C** |
| HW Thermal Slowdown | **Not Active** |
| SW Thermal Slowdown | **Not Active** |
| HW Power Brake Slowdown | **Not Active** |
| HW/SW Thermal Slowdown Counters | **0 us** |
| Clocks Event Reason: Idle | **Active** |
| Performance State | **P0** |

The 85-86 C values observed immediately after the long
Llama benchmark were **1-2 C below the driver's 87 C
target**, not above its reported 97 C hardware-slowdown
threshold. The later 45 C reading, together with 50-54 C
cooldown readings, is encouraging evidence of heat
dissipation at light/no workload.

**Interpretation limits:** target temperature is the GPU's
thermal management target, **not** a fail/pass threshold
for lifetime safety; 97/100/105 C are **NOT recommended
operating setpoints**. A single post-load report with
`HW/SW Thermal Slowdown: Not Active` and counters
`0 us` does not prove whether throttling occurred during
any earlier benchmark or whether future sustained use
will remain thermally stable. `P0` is a performance-state
designation, not proof of high GPU utilization; `Idle:
Active` is the event reason reported at that instant.
Ignore deprecated-clock feature warnings unrelated to
the benchmark, unless an actual driver/clock issue
occurs.

**Proceed cautiously with short A3 targeted tests once
the new `--case-id` offline tests pass**, with concurrent
`nvidia-smi` monitoring in another CMD. Do not run
long multi-model benchmark loops while temperature is
approaching 87 C and still rising; allow cooling
between models. If sustained temperatures are unusual
for this laptop, significant clock/performance drops,
unusual fan behavior or stability problems occur, stop
and investigate cooling before further stress.

No hardware change, driver settings change, router
modification, model download or memory migration was
performed by this documentation update.
