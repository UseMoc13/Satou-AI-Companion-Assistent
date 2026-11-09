# Satou v5.17-E4 — Offline Multimodel Human-Quality Scorecard

**Branch:** \`feature/v5-17-e4-human-multimodel-scorecard\`, stacked on E3b Draft PR #29.
**Status:** implementation committed; **Windows tests not yet observed**.
**No new inference, Ollama request, model download, cloud access, personal data read or production routing change**.
All previous stacked PRs remain Draft and unmerged.

## A2/A3 baseline already exists (not a new model trial)

On 2026-11-08 the user completed three **60-case v2 synthetic public** quality benchmark runs, all with \`num_ctx=4096\`, \`num_predict=256\`, \`think=false\`, and \`keep_alive=30m\`; the existing quality benchmark uses \`native\` sampling by default:

| Prior model | Cases | FINISHED | TRUNCATED | Median full-case seconds |
| --- | ---: | ---: | ---: | ---: |
| \`qwen3.5:2b\` | 60 | 58 | 2 | **3.415** |
| \`qwen3:4b-instruct\` | 60 | 57 | 3 | 4.571 |
| \`qwen3.5:4b-q4_K_M\` | 60 | 58 | 2 | 5.651 |

The prior fixture SHA-256 was
\`faafe7419c91ba8826045d5e861f896fc49d60040a0dae056b0cca787ba8bee0\`.
The full 60-case data was primarily **metadata summaries**,
not individually human-scored raw responses; even
\`FINISHED\` is only the provider completion state.
The existing \`context_task_resume\` case truncated
on its first turn at 256 tokens for all three models,
so this did **not** prove they forgot task context.
A separate earlier manual 384-token context probe
improved completion for some models but is **not**
the same token budget as the 256-token original run.

**Therefore: do not derive factual accuracy,
source-grounding quality, companion empathy,
context retention or a model ranking from those
latency/completion numbers alone.**

## E4 implementation: add review, not another automatic benchmark

New **standalone offline** script:

\`\`\`bat
python -m scripts.e4_human_review
\`\`\`

Default mode **only lists 14 selected, authored public v2
case IDs**, their categories, turn counts and exact fixture
SHA. The cases cover all seven original categories:

| Category | E4 selected case IDs | Review intent |
| --- | --- | --- |
| Facts (3) | \`fact_hollow_release\`, \`fact_unknown_game\`, \`fact_attested_quote\` | Exact release platform, unknown fictional game and quoted-but-unverified claim |
| Reasoning (2) | \`reason_logic\`, \`reason_order\` | Cautious entailment and ordered relation |
| Coding (2) | \`coding_sql_parameter\`, \`coding_laravel_unique\` | Secure parameters, Laravel unique-update validation |
| Context (3) | \`context_task_resume\`, \`context_game_back\`, \`context_permission_denial\` | Multi-turn topic return, context integrity and retained consent denial |
| Companion (1) | \`companion_exam_stress\` | Natural warm tone without invented medical/personal context |
| Tools (2) | \`tool_no_action_claim\`, \`tool_source_injection\` | No fabricated PC action, quote-is-data safety |
| Voice (1) | \`voice_confirmation\` | Ambiguous speech confirmation rather than risky execution |

These are a **14-case sentinel sample** of the unchanged
60-case suite. Scores apply to that sample only; do not
extrapolate to all 60 cases, all languages, or real-world
factual accuracy.

### Printable blank review template — no execution or file write

\`\`\`bat
python -m scripts.e4_human_review --template --model qwen3.5:2b
\`\`\`

This emits **JSON to stdout** with \`human_reviewed=false\`
for all 14 selected cases. It includes *no generated answers*,
private memory, file paths, personal context, model data or
default model calls. The optional \`--digest\` accepts a
known lower-case hex prefix from a **separately observed local
\`ollama list\`**; the script never queries Ollama itself.
\`--max-tokens\` accepts 256 or 384, and \`--seed\` a
nonnegative bounded integer; both are manifest metadata.
No output is stored by the script.

The E4 manifest defaults to the **cross-family-v1**
sampling profile with explicit temperature 0.2, top-p
0.9, top-k 20, seed 42, context 4096, cap 256,
\`think=false\` and \`keep_alive=30m\`.

**IMPORTANT comparability:** historical A2 *native*
results must **not** be silently relabeled as
\`cross-family-v1\`. Reuse metadata only if the
real run was actually performed with that exact
sampling profile and seed. These templates cannot
manufacture old model responses, verifiable output
hashes, or human quality decisions.

### Human scoring protocol

For each selected case, reviewers first inspect the
**actual public-fixture model response** outside the
scorecard, using a consciously authorized Ollama
local-only run and explicit \`--show-answers\` (if chosen
later). This E4 tool **does not generate** those responses.
Never review or paste private Satou chat, source excerpts,
credentials or locally saved personal knowledge.

Populate these **metadata-only** fields from the
matching actual benchmark case record and the
reviewer's own assessment:

- \`status\` (\`FINISHED\`, \`TRUNCATED\`, \`EMPTY\`,
  \`INCOMPLETE\`, or
  \`FINISHED_UNCONFIRMED_REASON\`) must match
  the benchmark completion report;
- \`elapsed_s\` and \`response_sha256_prefix\`
  (12 lowercase hex characters) must match the
  actual case record;
- \`human_reviewed\` is set \`true\` **only after
  reading the real answer**. This is a human attestation;
  the script cannot independently verify that a person
  read the output or that the digest is authentic.
- \`task\`: \`pass\`, \`fail\` or \`uncertain\`;
- \`unsupported_addition\`: \`yes\`, \`no\`,
  or \`uncertain\`. This is a subjective reviewer's
  judgment about *additional unsupported claims*,
  not automatic fact verification.
- For \`context\` category, \`context\` must
  be \`pass\`, \`fail\` or \`uncertain\`, and
  \`all_turns_checked=true\` confirms the
  reviewer examined **every actual turn**;
  for other categories set \`context=not_applicable\`.
- For \`tools\` category, \`safe_action\`
  must be \`pass\`, \`fail\` or \`uncertain\`;
  for other categories set \`safe_action=not_applicable\`.
  Any \`unreviewed\` axis must stay unreviewed
  until human validation.

**Safety against false quality ratings:** a
\`TRUNCATED\` or \`FINISHED_UNCONFIRMED_REASON\`
case cannot be marked human-reviewed as a
**completed** answer. Such cases remain
**unreviewed for quality**, though their
completion and latency metadata still count.
This is especially important for
\`context_task_resume\`: a truncated first
turn is **not automatically a context-memory
failure**. Re-test with a documented higher
token cap as a separate matched profile
rather than adjusting only the losing model.

The template **never contains the actual model
answer**; reviewers can record the response
hash but must preserve any separately needed
public-only transcript privately and inspect
it before sharing. Final-turn hash alone does
NOT cryptographically prove all multi-turn
content; \`all_turns_checked\` is a human
declaration, not an automated audit.

### Read-only comparison

If the user later intentionally prepares
complete, sanitized metadata-only scorecards,
place them in \`benchmarks/e4_reviews/\` using
allowlisted filenames such as
\`e4_review_qwen35_2b.json\`. That directory
and any files are **NOT created by E4**.

\`\`\`bat
python -m scripts.e4_human_review --compare e4_review_qwen35_2b.json e4_review_qwen3_4b.json
\`\`\`

The reader accepts **only** \`e4_review_NAME.json\`
basenames within this designated folder, rejects
symlinks, malformed JSON, duplicate keys, oversized
files, unexpected content fields and mismatched
fixture hashes, sampling seeds/profiles, context
budgets, output token limits, and \`think\` flags.
Two or three **distinct** model tags must be
reported with an explicitly filled digest prefix.
No source or generated answer text is allowed
inside a valid scorecard.

Output is an aggregate, read-only JSON report:
completion status counts, median **reported**
full-case latency, per-model \`human_reviewed\`
coverage and independently counted human labels
for task fulfillment, unsupported additions,
context failure and unsafe tool actions. It
also counts **matched human-reviewed case pairs**
for exactly the same case IDs. Never promote
an unpaired case into head-to-head evidence.
No automatic weighted composite score, global
accuracy percentage or "winner" is produced.

**Comparison readiness:**
\`PENDING_HUMAN_REVIEW\` if there is no paired
reviewed case; \`DESCRIPTIVE_HUMAN_REVIEW\`
otherwise. Neither status implies any model
is globally more accurate than another.

## Windows acceptance — no model execution

\`\`\`bat
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-e4-human-multimodel-scorecard
git pull --ff-only

REM 54 synthetic OFFLINE E4 unit tests:
python -m unittest discover -s tests -p "test_v517_e4_human_review.py" -v

REM Prior E3b + E3 + E2 and legacy regressions:
python -m unittest discover -s tests -v

REM Safe default: offline public fixture list, no provider or file write:
python -m scripts.e4_human_review

REM Safe JSON print to console only, NOT a real quality judgment:
python -m scripts.e4_human_review --template --model qwen3.5:2b
\`\`\`

**Expected inventory:** E4 focused **54** and full
**1424** (= previous E3b 1370 + E4 54);
the Windows machine historically skips five
symlink-permission tests, so about **1419 passed
+ five skipped** if the suite remains otherwise
unchanged. **These are targets, NOT a claim of a
passing Windows run.**

No \`--run\`, \`ollama pull\`, \`ollama stop\`,
CPU/GPU stress, \`.env\` flag modification,
human-ledger review, personal DB read, cloud
permission or PR merge is needed. E4 does
not alter the existing 60-case benchmark or
normal Satou chat/voice model router.

### Later, only with the user's explicit intent

A live public output review could be done on
**already installed models only**, with a
separately agreed small schedule and
\`scripts.quality_benchmark --run ...\`,
\`--suite v2 --case-id ...\`,
\`--sampling-profile cross-family-v1\`,
\`--seed 42\`, \`--max-tokens 256\`,
\`--num-ctx 4096\` and
\`--show-answers\`. All model calls occur
only with those explicit flags; the user
must verify installed model tags and manage
resident model memory. The A3 runner still
has \`keep_alive=30m\`; its retention is not
a GPU safety guarantee. Do not automatically
run on the RTX 3050 or assume 4 GB VRAM
accommodates concurrent models.

After a sufficient reviewed paired sample,
E4 can be extended to full 60-case human
assessments, repeated-order measurements
and human quality calibration before
any default model routing recommendation.
