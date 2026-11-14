# Satou S10.5-B — Natural Intent Quality Benchmark

## What changed

This stage adds a **curated 64-case** Indonesian/English benchmark to
measure the safe intent-routing *policy*, not to expand the computer
permissions. The corpus includes:

- literal UI labels (including the live-observed voice phrase
  `Cek error di layar`);
- locally model-assisted screen location questions, with intended short
  targets for manual comparison;
- status and workspace read-only tools;
- explicit S10.5-A reference followups with and without valid context;
- negative chat/question cases, multi-step/unsafe actions, ambiguous
  deictic targets, and simulated STT errors.

The corpus is synthetic/hand-labeled and intentionally includes no
private screen text, credentials, file contents, recordings, or account
data. It is **not** an actual microphone/STT benchmark or real-world
intent accuracy estimate.

### Default benchmark: no Ollama, no screen and no tools

Run from the repository root in PowerShell:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/structured_router_s10.py scripts/benchmark_intents_s10_5.py
python -m scripts.benchmark_intents_s10_5 --show-misses
python -m unittest tests.test_intent_benchmark_s10_5 tests.test_structured_router_s10 tests.test_voice_structured_router_s10_4 -v
python -m unittest discover -s tests -q
```

The default script checks only the Python gates, local literal search
target parsing and context eligibility. It does **not** call Ollama,
read files in the workspace, execute a registry tool, use the
microphone, inspect UIA, take a screenshot or run Tesseract. It reports
`gate_accuracy`, `gate_false_positives`, `literal_correct`,
`literal_total`, confusion counts, and in-process p50/p95 gate
latency in milliseconds. `by_group` separates error rates by literal search, model-dependent wording, read-only tools, context followups, chat, STT-like noise and unsafe instructions. `--show-misses` includes only fixture IDs,
stages and class labels, never model output or user screen contents.
A nonzero exit code indicates a **reproducible gate/literal regression**.

### Optional local-model comparison (explicit manual action)

```powershell
python -m scripts.benchmark_intents_s10_5 --local --model qwen3.5:2b --show-misses
```

This sends **only the curated fixture utterances** to the installed
Ollama model at the configured localhost endpoint. It uses the same
S10.3 structured proposal functions with a temporary, non-executing
`SafeToolRegistry`; it cannot run the requested tool, read the
screen or issue a real capture permission. `--local` is OFF by default
and no cloud model is used. The benchmark reuses the local model for
30 seconds between calls, then follows the regular model residency
policy. The optional `--limit N` evaluates the first N cases only;
for final metrics run the full set.

`proposal_correct` checks both tool name and exact target for
proposals where a target is specified. `proposal_errors` groups
exceptions without revealing prompts, private paths or raw replies.
`proposal_latency_ms` is the elapsed proposal time, not STT/audio
capture or confirmation/screen-search time. A model can decline a valid
request: this is recorded as a miss, **not** silently treated as a pass.
Model comparison does not alter router settings or learn new
permissions from failed cases.

Use the same command for another locally installed model if desired
(e.g. `qwen3.5:0.8b`); compare scorecards, but avoid interpreting a
small hand-labeled corpus as definitive accuracy. The experiment is
separate from voice execution and does not change automatic model
routing.

## Hardening included

S10.5-B also closes three **pre-model** failure modes:

1. A combined request, e.g. `Cari teks Error di layar dan cek status
   komputer`, cannot be silently reduced to one tool.
2. An ambiguous reference, e.g. `Cari tombol ini di layar` or
   `Cari teks di layar`, cannot trigger model-suggested screen target
   extraction. The explicit, separately enabled S10.5-A `yang tadi`
   followup path is not affected.
3. Explanatory queries (`Jelaskan status komputer`) do not initiate
   system inspection. Strict, explicit commands such as `Show files
   in workspace` still map to the existing read-only tool.

This is a gate improvement, **not** an agent upgrade. The voice path
still needs F8 to accept the transcription; screen routes require a
separate typed TARGET and typed YA for each scan; read-only system
tools require typed YA. The model cannot run arbitrary commands,
click, type, inspect images or use permissions inherited from earlier
turns.

## Followup evaluation and next stage

After benchmark baseline passes on Windows, collect a **small set of
non-sensitive, manually transcribed paraphrases** that fail routing
without including screenshots or private paths. Extend the curated
corpus and measure false-positive regressions before considering any
broader local model classifier. Do not turn off consent simply because
a model achieves a higher score. S10.5-B has not yet been re-run on the
user's Windows installation at the time of this commit.


## Windows evaluation — 14 Nov 2026 and targeted reliability patch

The user ran the first S10.5-B evaluation on Windows successfully.
Offline gate benchmark: **64/64**, 0 false positives, literal target
extraction **14/14**. Focused tests: **45/45**. Full regression:
**979 collected, 1 skipped**, no failures.

With explicit `--local --model qwen3.5:2b`, structured proposals:
**60/64 = 93.75%**, **0 proposal exceptions**. Breakdown:
screen/model phrasing 6/8, read-only proposals 10/12, all other
groups passed. Four misses were mapped to actual fixture statements:

| ID | Original request | Baseline failure | Change |
| --- | --- | --- | --- |
| S10B-020 | Where is the Settings menu? | Wrong screen target, correct tool | The user-supplied `Settings menu` label is now grounded as `Settings` before interpreting model paraphrase |
| S10B-022 | Cari pegs error di layar | Wrong target after simulated STT misrecognition | **Intentionally unresolved.** Do not silently assume `pegs` means `teks`. User should correct F7, then confirm F8 |
| S10B-027 | Python version | Qwen proposed none | Strict full-phrase system_status rule, no model required |
| S10B-033 | Periksa file yang ada di workspace | Qwen proposed none | Strict full-phrase workspace_files rule, no model required |

A reliability patch adds regression tests for each deterministic
read route, compound-action refusal, Settings-menu grounding and
manual STT correction. It does not enable new tools, change policy
flags, or alter the existing F8/TARGET/YA approval sequence.

The benchmark now also reports **`local_model_calls`**,
**`model_assisted_cases`** and **`model_assisted_latency_ms`**,
so in-memory deterministic routes no longer hide the actual duration
of model-assisted proposals in the reported median.

### Recheck after targeted patch (Windows PowerShell)

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/local_screen_intent.py satou/tools/structured_router_s10.py scripts/benchmark_intents_s10_5.py
python -m scripts.benchmark_intents_s10_5 --show-misses
python -m unittest tests.test_intent_benchmark_s10_5 tests.test_structured_router_s10 tests.test_voice_structured_router_s10_4 -v
python -m unittest discover -s tests -q
python -m scripts.benchmark_intents_s10_5 --local --model qwen3.5:2b --show-misses
```

A 63/64 result is **plausible, not guaranteed**, because S10B-022
has ambiguous STT-like input and the model may produce different
validated targets. Avoid modifying the curated expected label merely
to inflate the score. Correct STT in voice mode with F7 and
obtain the user's acceptance (F8). The real Windows regression
and benchmark after this patch have **not yet been reported**.
