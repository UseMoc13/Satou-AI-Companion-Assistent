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
