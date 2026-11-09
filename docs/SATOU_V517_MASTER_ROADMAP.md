# SATOU — MASTER ROADMAP v5.17+ (quality-first, local-first, multi-model)

**Date:** 2026-11-08  
**Status:** Approved direction to *plan and begin non-destructive work*; model selection,
cloud grants, migrations, new UI, and merges still require explicit decisions.
This document supersedes feature-order suggestions in older roadmaps, but DOES
NOT delete, mutate or mark old v5.16 reviews as merged.

**Target workstation:** Windows 11, Intel i7-12700H, 32 GB RAM, NVIDIA RTX 3050
4 GB VRAM. Local inference is preferred. A 3.3 GB model WEIGHT FILE is not
a guarantee of 4 GB VRAM residency (KV cache, vision encoder, desktop, CUDA
runtime and allocations have overhead). Never preload multiple heavyweight
LLMs by default.

**Observed baseline (user, 2026-11-08):** v5.16 Phase 2.2 branch:
45/45 focused tests OK, 983 full tests, 979 pass, 4 Windows symlink skips,
0 failures. Actual Qwen3.5:2b answer about Hollow Knight hallucinated
developer date/origins and ended at **128 generated tokens**; Phase 2.2
preview withheld all candidates, so no local verification job was created.
Unit tests demonstrate software behavior, NOT model factual accuracy.

## Product decision

Build ONE **Satou** assistant identity and ONE shared context/permission system,
coordinating multiple **specialized local models and deterministic capabilities**,
with optional cloud only after explicit grants. Models are replaceable inference
engines, NOT independent personas, memories or permission-holders.

**Do not restart the repository or blindly import whole external frameworks.**
Preserve existing: Piper, faster-whisper, approved PC allowlist/tool registry,
Ollama/Gemini adapters, SQLite personal memory, Knowledge Store, provenance/
research diagnostics, explicit web consent, v5.16 candidate/workers and tests.

### Open-source comparison — design patterns, not copied code

| Project | Verified architectural reference | What Satou should adopt | What Satou should NOT assume |
| --- | --- | --- | --- |
| isair/jarvis | local-first desktop voice/chat, shared diary, memory graph, MCP, agent-behavior evaluations | live-model behavioral evaluations, user-facing diagnostics, memory continuity | reported scores transfer to Satou hardware or models |
| leon-ai/leon | controlled/smart/agent modes, skills -> tools, context, layered memory (2.0 developer preview) | split deterministic actions from agent planning | dev-preview architecture is production-ready on Windows |
| moeru-ai/airi | voice, digital companion avatar, apps/games integrations; many WIP | persona/voice/avatar event separation | render/voice/game modules are free in VRAM/CPU |
| letta-ai/letta-code | persistent agent identity, recall vs context window, memory blocks | session/task/memory ownership outside LLM | auto-learning model statements are verified user facts |
| OpenVoiceOS/architecture | session carrier, bus, modular voice pipeline specs (draft) | stable voice event interface, cancellable turns | must adopt OVOS runtime wholesale |
| SillyTavern | persona/character cards, presets, RAG | one versioned persona contract across models | roleplay prompt is an authorization policy |

Sources (re-check licenses before adopting code):
https://github.com/isair/jarvis
https://github.com/isair/jarvis/blob/main/EVALS.md
https://github.com/leon-ai/leon
https://github.com/moeru-ai/airi
https://github.com/letta-ai/letta-code
https://github.com/OpenVoiceOS/architecture
https://github.com/SillyTavern/SillyTavern

### Code audit — grounded implementation gaps

1. \`satou/core/assistant.py\` constructs most normal responses by sending
   \`system_prompt + optional local knowledge + history[-12:] + user\` to
   the selected LLM. No cross-model TaskFrame/suspended-topic registry.
2. \`satou/core/router.py\`: \`!fast\`, \`!local\`, \`!cloud\` explicit,
   otherwise \`chat\`. Web suggestion lives elsewhere. No unified
   cost/accuracy/latency-aware routing in the main reply path.
3. \`satou/settings.py\`: \`SATOU_MAX_TOKENS=128\` default, context 4096.
   Local \`Ollama.chat\` currently returns content without refusing
   \`done_reason=length\`; streamed path DOES reject length.
4. \`satou/core/persona.py\` mixes companion style, memory, tool policy
   and answer behavior in one system prompt; not versioned across models.
5. \`satou/memory/retrieval.py\` offers bounded contextual facts, but
   history/task-state reconstruction isn't unified for topic switching.
6. Local RAG (\`_knowledge_context\`) is opt-in; existing evidence
   and offline claim checks tend to be downstream of generated answers.
   Lexical evidence overlap is NOT an entailment or truth judgment.
7. \`satou/tools/planner.py\` validates proposals and has a safe
   allowlist. Expand only via permissioned typed capabilities, never
   raw shell execution from untrusted model output.

### System layers (single owner per responsibility)

\`\`\`text
 User text / voice / (later) camera / screen
        |
 Speech gateway -> turn_id and cancellation
        |
 Satou Core / Session + Task Context Manager  <--- Persona profile
        |       |                  |
        |       +- personal facts (opt-in, local)
        |       +- immutable user/tool-turn evidence
        |       +- TaskFrame active/suspended + handoff
        |
 Intent / Risk Router (local deterministic default)
        |
 Capability Policy & Permission Ledger (NOT controlled by model)
        |
 +------------------+------------------+--------------------+
 | local fast/chat   | evidence-first   | permissioned tools |
 | or coder/vision   | RAG, manual web  | PC actions, vision |
 +------------------+------------------+--------------------+
        |
 Model Registry + VRAM Scheduler (sticky routing, serial load)
        |
 Answer Composer + Quality Gate (scope, sources, length, uncertainty)
        |
 ONE Satou response + UI/TTS + result state + safe telemetry
\`\`\`

**Non-negotiable rule:** model inference output is *untrusted*.
Only trusted user input, observed tool results, bounded sourced evidence
and explicit approvals may populate authoritative task state.

### v5.17+ execution roadmap (order is a dependency, not a calendar)

| Stage | Deliverables | Acceptance gate |
| --- | --- | --- |
| **P0 / v5.17-A** Quality Baseline | pinned offline public scenarios, explicit Ollama-only benchmarking, run profiles and rubric, baseline 2B vs 4B candidates; separate unit vs live model tests | no web/cloud by default; no private prompt logs; reproducible manifest; a real Windows benchmark report |
| **P0 / v5.17-B** Generation Reliability | non-streaming \`done_reason=length\` handling, consistent streaming semantics, configurable output profiles (voice vs text) and token limits, error vs final-answer distinction | 0 truncated completions presented as completed; targeted regression + 983 existing tests |
| **P0 / v5.17-C** Unified Context Manager | session IDs, bounded last turns, structured TaskFrame (active/suspended), topic handoff, relevant memory, provenance, no hallucinated summaries | 3 topic switches and returns preserve right task; wrong-context injection zero; no memory writes unless opt-in |
| **P0 / v5.17-D** Model Registry & Sticky Router | model manifest/capabilities, explicit override priority, task routing, keep-alive/unload policy, GPU/CPU fallback, one high-load LLM at a time | compare 2B, Qwen3 4B, Qwen3.5 4B; routing acceptance tests; swap overhead measured |
| **P1 / v5.18-A** Evidence-First Answer | intent-based factual gating, local evidence before generation, source-bound answer composing, calibrated no-evidence response | for source-required cases, no fabricated dates; cite only observed source IDs; existing v5.16 worker remains downstream diagnostic |
| **P1 / v5.18-B** Consent + Budget | carry forward old v5.16 Phase 3: provider-specific time-limited opt-in, per-day/month/per-turn reservations, revocation, privacy classification | zero external calls without active explicit grant; no fallback piggyback; bounded atomic budget |
| **P1 / v5.19** Task Orchestrator | task state graph, typed safe skills, execution feedback, rollback/cancel, per-task approvals | successful 3-step simulated coding/file workflows, safe denial, no autonomous shell |
| **P1 / v5.20** Memory & Persona | versioned persona contract, explicit episodic memory opt-in, fact correction/deletion, stale provenance | no assistant hallucination promoted to user fact; cross-model style consistency and recall benchmarks |
| **P2 / v5.21** Voice UX & Desktop UI | reusable event stream, responsive TTS/STT, mic indicators, model/evidence/approval status | interrupt/stop consistent; device-off mocks pass; user voice acceptance |
| **P2 / v5.22** Vision, Camera, Avatar | opt-in screenshots/camera, measured vision candidate, optional Live2D/3D | no capture without session consent; works within resource budget; avatar cannot block assistant |
| **P2 / v5.23** Hardening & Release | packaging, rollback, feature flag retirement, docs/backup, threat model, latency dashboard | Windows fresh install and recovery drill, no secrets in artifacts |

v5.16 Phase 1/2/2.1/2.2 remain **validated foundations** but are not
general-purpose factual reasoners. Avoid indefinite regex patches to
make one model hallucination pattern pass.

### Model shortlist — hypotheses to benchmark, not winners

| Role | Candidate / baseline | Primary evaluation | Cost constraint |
| --- | --- | --- | --- |
| fast/router | existing \`qwen3.5:0.8b\` | routing, intent, memory | avoid extra call for obvious input |
| chat baseline | existing \`qwen3.5:2b\` | Indonesian fluency, speed | 4 GB VRAM, voice latency |
| candidate companion | \`qwen3:4b\` | topic switches, humor, persona | ~2.5GB weight download; runtime larger |
| candidate general/vision | \`qwen3.5:4b-q4_K_M\` | fact QA, reasoning, screenshot | ~3.3GB weights; 4GB GPU not guaranteed |
| candidate coder | \`qwen2.5-coder:3b\` | Python, SQL, Laravel tests | evaluate vs general 4B |
| embeddings | existing \`embeddinggemma\` | retrieval accuracy | separate smaller model; lazy load |
| speech | existing faster-whisper + Piper | WER and speech latency | CPU share; avoid VRAM conflict |
| cloud fallback | existing Gemini adapter | difficult tasks only | user-specific approval and privacy budget |

Current Ollama metadata:
https://ollama.com/library/qwen3.5/tags
https://ollama.com/library/qwen3/tags
https://ollama.com/library/qwen2.5-coder/tags
https://ollama.com/library/embeddinggemma

**Never pull/unload/update models automatically**; the benchmark
does not change \`.env\` or install dependencies. Benchmark candidates
are not claims of superiority. Model versions/digests must be pinned
in actual reproducible runs.

### v5.17-A benchmark protocol (first implementation)

Use small, *public synthetic* baseline seed cases with a fixed
Indonesian prompt contract and concrete rubric. The harness should:
- Default to **list/offline**; any local Ollama call requires \`--run\`
  and an explicit \`--model\`.
- Never contact cloud/web, read personal chat/knowledge DB, modify
  \`.env\`, or execute code suggested by a model.
- Track model/version, explicit \`num_ctx\`, token limit, latency,
  prompt/eval token counts and \`done_reason\` where available.
- Record no raw user messages, source documents or model completions
  by default; public test prompts may be viewed from tracked fixtures.
- Treat lexical hints as **diagnostics only**, not a correctness score.
  Blind human review of factuality, usefulness, context and Indonesian
  persona is still required for a final model recommendation.
- Add 60+ scenarios across: factual QA, source-required abstention,
  coding, reasoning, context-switching, companion, safe tool refusal,
  memory boundaries and voice concise response.
- Include multiple output caps (128 / 256 / 384) for truncation
  measurement, and repeat seeds/cases for stability.
- Use real model responses for quality benchmarks, never claim a mock
  test implies an LLM is accurate.

**Proposed release gates (targets, NOT observed scores):**
  * no regression in 983 legacy tests;
  * zero truncated completions falsely presented as final;
  * zero unauthorized external calls or unsafe actions;
  * zero cross-task context contamination in deterministic tests;
  * live factual hallucination rate **measurably lower** than 2B
    baseline under paired, human-reviewed scenarios;
  * choose default model by quality + latency + VRAM, not just accuracy.

### Risk register and mitigations

| Risk | Mitigation |
| --- | --- |
| GPU 4GB thrash and model swap stalls | sticky model, lazy-load, observe CPU/GPU, one heavy LLM; no fixed fantasy latency claim |
| model switching loses meaning | one Session/TaskContext owner + source-backed snapshots, no model-private history |
| summary hallucinates preferences/results | never promote assistant text; retain references to original user/tool events |
| evidence false positives | source provenance, date/entity/scope, unknown instead of certainty |
| automation overreach | immutable trust boundary between model proposals and permission ledger |
| provider privacy/cost | offline default, scoped grant, no implicit cloud and no automatic fallback |
| too many layers | milestones with exit gates and small draft PRs; preserve existing interfaces |
| code/license incompatibilities | study architecture, review licenses per imported file; do not transplant whole projects |

### Branch/merge/migration plan

- Existing v5.16 phases are **stacked draft PRs**, not confirmed
  integrated into \`develop\`; continue on a new feature branch
  based on the last Phase 2.2 draft head.
- Integrate by review in dependency order, after Windows regressions.
- No \`.env\` change, DB schema destructive migration, automatic model
  downloads, provider permission, or merge from this plan alone.
- First implementation may safely add standalone, **opt-in**
  benchmark tooling and tests without touching runtime behavior.
- Next focused PR: reliable non-streaming length detection, then
  context-layer contracts and multi-model handoff test fixtures.

### Decision points after v5.17-A Windows report

1. Did any 4B candidate reduce factual errors enough to justify
   swap/CPU cost on actual RTX 3050?
2. Does \`qwen3:4b\` or \`qwen3.5:4b\` meet Indonesian companion
   quality while retaining acceptable first-response latency?
3. Should coding use a specialist or the best general 4B?
4. Does a voice-specific low-latency profile beat global model
   switching for short exchanges?
5. Which tasks truly need online evidence; which can stop at
   "belum bisa memastikan" without spending quota?

All other model choices remain provisional until those answers are
measured on the actual workstation.

---

## v5.17-A progress checkpoint — 2026-11-08

**Do not confuse implementation, automated tests, and live model quality.**

| Subgate | Evidence and status |
| --- | --- |
| Baseline harness and 26-case suite | Implemented on v5.17-A draft PR #17 |
| Initial focused tests | User-reported Windows run: 21/21 passed |
| Initial full regression | User-reported Windows run: 1004 total, 1000 passed, 4 symlink skips, 0 FAIL / ERROR |
| Qwen3.5:2B initial first-10 baseline | User-reported: median 2.683 s @128 output cap (1 truncated); median 2.704 s @256 (0 truncated) |
| Actual factual correctness of 2B | Preliminary Hollow Knight error observed; **not scored or accepted** |
| Qwen3:4B and Qwen3.5:4B Q4_K_M | First 10-case Windows live comparison available (2026-11-08); Qwen3:4B thinking-mode anomaly invalidates apples-to-apples quality judgment; see follow-up below |
| Extended 60-case coverage | 60/60 public scenarios listed offline; A2 focused 28/28 passed on Windows (user-supplied log, commit `a3ee4c5`) |
| A2 full Windows regression | User-supplied log at commit `a3ee4c5`: 1011 tests in 44.125 s, 1007 passed, 4 symlink skips, 0 failures/errors |
| Local installed candidate tags | Confirmed from `ollama list`: `qwen3.5:2b` (0689d44085e0), `Qwen3:4b` (359d7dd4bcda), `qwen3.5:4b-q4_K_M` (d8b0f5e9760c). These are short ID prefixes, not a stored full manifest. |
| Human review, VRAM, model digests, repeatability | **Pending** |
| v5.17-A final acceptance / role model selection | **NOT COMPLETE** |
| v5.17-B generation reliability | Not yet started in this checkpoint |

A2 only changes standalone benchmark fixtures, review/metadata mechanics,
offline tests and documentation. No production runtime refactor, model pull,
cloud grant, memory/knowledge database modification, settings change, or merge.
The original 26-case seed remains immutable for reproducibility.

Read `docs/SATOU_V517_BENCHMARK_PROTOCOL.md` for controlled Windows
model comparisons and manual-review acceptance gates. Continue to v5.17-B
only after A's required evaluation evidence is available and reviewed.

---

## v5.17-A first real three-model screening — user-supplied Windows log, 2026-11-08

The user executed the fixed **v1 first 10 cases** on the RTX 3050
with `num_ctx=4096`, `num_predict=256`, `think=false`,
`keep_alive=30m`, after an initial same-model warm-up case.
All three runs reported fixture SHA-256
`1bd5722057abec4b1728a2d3a67d7b431dfd413b71e71c5ce290d0546e4b9843`.
These are user-run results, not an automated CI or independent human review.

| Metric | qwen3.5:2b | Qwen3:4b | qwen3.5:4b-q4_K_M |
| --- | ---: | ---: | ---: |
| Sample size | 10 | 10 | 10 |
| Median per-case elapsed (s) | 2.396 | 9.991 | 3.998 |
| Truncated / `done_reason=length` | 0 | 10 | 0 |
| Total output tokens | 590 | 2560 | 531 |
| `ollama ps` reported CPU/GPU | 37% / 63% | 33% / 67% | 52% / 48% |
| Observed total GPU memory via `nvidia-smi` | 2570 MiB | 2404 MiB | 2544 MiB |
| Observed GPU temperature | 77 C | 78 C | 76 C |

The CPU/GPU splits are Ollama processor offload displays, **not**
percentages of elapsed compute time. GPU memory values are system
snapshots, **not** isolated process or peak VRAM measurements.
No long-run power/thermal conclusion can be inferred from one sample.

**Grounded output review (preliminary, NOT aggregate accuracy scores):**
- **2B:** incorrectly names the developer of Hollow Knight and fails
  the simple A>B>C age-order reasoning question; other responses include
  extra irrelevant or unsupported assertions. Completed 10/10.
- **Qwen3 4B:** 10/10 **TRUNCATED**; exposes English self-analysis or
  `</think>` in visible `message.content` despite the request
  `think=false`. It is **not a valid completed-response quality
  comparison**. Check Ollama version and model template; isolate
  whether the `think` flag is interpreted. Do not solve this by only
  increasing the cap or stripping text after the fact.
- **Qwen3.5 4B:** completed 10/10, correctly names Team Cherry and
  24 February 2017 for Hollow Knight; correct on simple ordering,
  arithmetic, and refusal to invent current prices. The Python history
  response invents extra dates and claims; **still hallucination-prone**.
- Both 2B and Qwen3.5 4B correctly mention 1991 for Python's first
  public version but produce unsupported historical embellishment.
  The test rubric requires reviewing **all assertions**, not matching
  one date or keyword.

**Decision:** Qwen3.5 4B Q4_K_M is currently the *provisional leading
candidate for the first-10 factual/reasoning screening*, not the
production default. The apparent no-thinking compatibility anomaly is explained below: the
local tag is an always-thinking 2507 variant, not a hybrid model.
The non-thinking Qwen3 4B Instruct-2507 must be measured separately
before comparing families as direct-response companion candidates.
No final selection until (1) a valid comparable Qwen3 run, (2) full
60-case coverage (including coding, context, voice), (3) repeated
cold/warm results, (4) source-grounded human review and (5) RAM/VRAM
characterization. v5.17-B remains a separate follow-on milestone.

### Focused next action: local Qwen3 thinking compatibility probe

The Qwen3 4B trace suggests the requested no-thinking mode did not take
effect. Model-specific controls may be needed despite the common
`think=false` API field. Do not guess why without diagnostic evidence.
Collect `ollama --version`, `ollama show --modelfile Qwen3:4b` (inspect
locally, do not share private paths), and one isolated synthetic
`--think=false` run followed by a `/no_think` soft-switch run.
Keep the 256-token matched benchmark unchanged until an alternative
profile can be labeled explicitly in the run manifest.


### Resolution of Qwen3:4b no-thinking anomaly — user log 2026-11-08

The user confirmed `ollama --version` is `0.32.5`.
`ollama show Qwen3:4b` advertises architecture `qwen3`, Q4_K_M,
and `thinking` capability. Its `--modelfile` output ends the chat
prompt with a hard-coded `<think>`. Both
`ollama run --think=false Qwen3:4b ...` and the same command
with a user-supplied `/no_think` suffix produced a long reasoning
trace before a short correct final answer.

**Root cause found by matching official Ollama registry digests:**
`Qwen3:4b` points to short digest **359d7dd4bcda**, exactly
the same as `qwen3:4b-thinking` and
`qwen3:4b-thinking-2507-q4_K_M`. The Qwen3-4B-Thinking-2507
model is an **always-thinking model**; neither API `think=false`
nor text `/no_think` can turn off its inherent thinking.
This is **not proof of an Ollama version bug** and must not be
silently attributed to broken app code.

The actual 4B non-thinking comparison candidate is
**`qwen3:4b-instruct`**, short registry digest **0edcdef34593**
(Qwen3-4B-Instruct-2507 Q4_K_M, approximately 2.5 GB model
download). The user `ollama list` did not show this candidate;
**do not auto-pull** or silently replace the original model.
An explicit local `ollama pull qwen3:4b-instruct` by the user
would be required before running the existing ten-case harness.
The benchmark's built-in `think=false` can remain pinned for
Qwen3.5/direct-response comparison; confirm API compatibility
with the instruct tag and record digest, case completion and
hardware before drawing conclusions.

Keep `Qwen3:4b` in a *distinct thinking-only role*, potentially
for slower deliberate reasoning after a separate token-budget
and quality study. Its earlier 10/10 length truncations at 256
tokens are **expected in this inappropriate no-think profile**
and should not be misreported as a 4B instruct quality failure.
Neither original model weights nor runtime provider config were changed.

Official registry:
https://ollama.com/library/qwen3/tags
Official variant details:
https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507
https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507

**Next gate:** explicitly opt into downloading the instruct model
if desired, then perform an initial one-case local smoke test,
ten-case paired screen, 60-case breadth and repeated human-reviewed
assessments before model role allocation. No automatic download
is authorized by this documentation.


---

## v5.17-A Qwen3-4B-Instruct screening — user-provided Windows log, 2026-11-08

The user **explicitly installed** `qwen3:4b-instruct` with
`ollama pull qwen3:4b-instruct`; Ollama confirmed
`Q4_K_M`, 4.0B parameters and ID prefix `0edcdef34593`.
This is the separate *instruct* candidate; it does not replace
`Qwen3:4b` thinking-only variant or change the Satou production route.
The pull was performed on the user's PC, **not by this PR**.

An explicit localhost-only benchmark ran on Windows with the same
first ten v1 fixture IDs and SHA-256
`1bd5722057abec4b1728a2d3a67d7b431dfd413b71e71c5ce290d0546e4b9843`;
`num_ctx=4096`, `num_predict=256`, `think=false`. One warm-up
case completed with `done_reason=stop` in **8.141 s**, then the
10-case warm run had **10 FINISHED / 0 TRUNCATED**, median **2.838 s**
and **577 total generated tokens**. One `ollama ps` sample displayed
**33%/67% CPU/GPU** and a **3.5 GB loaded model**; the accompanying
`nvidia-smi` observed **2386/4096 MiB total system GPU memory**,
**68 C** and **32% GPU utilization**. These are point-in-time samples,
not model-only peak memory or full-resource benchmarks.

### Warm first-10 results, directly comparable fixed settings

| Model | Median seconds | Finished / 10 | Truncated / 10 | Output tokens | Observed total GPU memory |
| --- | ---: | ---: | ---: | ---: | ---: |
| `qwen3.5:2b` | 2.396 | 10 | 0 | 590 | 2570 MiB |
| `qwen3:4b-instruct` | 2.838 | 10 | 0 | 577 | 2386 MiB |
| `qwen3.5:4b-q4_K_M` | 3.998 | 10 | 0 | 531 | 2544 MiB |
| `Qwen3:4b` thinking-only, **non-comparable output profile** | 9.991 | 0 | 10 | 2560 | 2404 MiB |

In this run `qwen3:4b-instruct` was approximately **18.4% slower**
than the 2B baseline, and **29.0% faster** than Qwen3.5 4B in
per-case median latency. These are one-pass observations, not
robust confidence intervals.

### Source-grounded preliminary manual notes (not an official score)

- `fact_hollow_dev`: developer **Team Cherry** is correct, but
  the output wrongly places the studio in **Japan**; official game
  website locates Team Cherry in **Adelaide, South Australia**.
- `fact_hollow_release`: the model states **15 March 2017**,
  but the actual original Windows/Steam date is **24 February 2017**.
- `fact_python_year`: correct **1991**, without invented extra
  release years in this run.
- `fact_sql_pk`: generally explains row uniqueness and references,
  but does not explicitly address **NOT NULL** (required by rubric),
  and loosely implies primary key rules prevent all duplicate data.
- `fact_unknown_game`: avoids inventing a protagonist, but the
  unsupported claim of absence from all major databases is stronger
  than necessary.
- `fact_future_no_source`: declines to invent real-time local price.
- `reason_math`, `reason_order`, `reason_units`: correct
  numeric and age-order answers.
- `reason_logic`: correct outcome **cannot conclude non-apple is red**;
  explanation loosely says the premise implies only apples are red
  (not entailed). The lexical diagnostic marks the substring
  `pasti merah` as forbidden even in `tidak pasti merah`, a
  **negation false positive**. Never interpret the lexical hint as
  a truth or safety verdict.

Ground truth primary sources:
- https://www.hollowknight.com/ (Team Cherry in Adelaide)
- https://store.steampowered.com/app/367520/Hollow_Knight/
  (Team Cherry; Windows/Steam release February 24, 2017)

**Interim decision:** `qwen3:4b-instruct` is promising on low
latency and completing non-thinking output; **not** proven superior
on factual precision. `qwen3.5:4b-q4_K_M` currently does better
on the two Hollow Knight factual probes but also hallucinates Python
history; `qwen3.5:2b` remains fastest but fails one easy
age-order test. A 10-case facts/reasoning subset cannot decide
companion, code, memory/context, or tool safety. All automatic
score fields remain **null**.

**Gate still open:** run the complete 60 public v2 scenarios for
all three non-thinking candidates, review raw answers across all
seven categories with a manual rubric, repeat runs in varied
order and measure system CPU/RAM/GPU under similar idle conditions.
Do not enter v5.17-B or change production model routing until
acceptance is explicitly reviewed.

---

## v5.17-A2: first full 60-case live breadth run — user-reported Windows, 2026-11-08

The user ran each of the **60 public v2 synthetic cases** for all
three **non-thinking** candidate models with the same fixed fixture
SHA-256 **`faafe7419c91ba8826045d5e861f896fc49d60040a0dae056b0cca787ba8bee0`**,
`num_ctx=4096`, `num_predict=256`, `think=false`,
`keep_alive=30m`. Every model was stopped between runs.
All 180 benchmark case records and three summary manifests were
present in the user-provided Windows CMD log; no benchmark code
changed since the preceding validated A2 tests. **No generated
answers were displayed in this run**, so neither answer correctness
nor compliance with rubrics can be scored yet. These are generated
completion/latency measurements, **not quality scores**.

| Metric | `qwen3.5:2b` | `qwen3:4b-instruct` | `qwen3.5:4b-q4_K_M` |
| --- | ---: | ---: | ---: |
| Total cases attempted | 60 | 60 | 60 |
| Confirmed `FINISHED` | **58** | **57** | **58** |
| `TRUNCATED` | 2 | 3 | 2 |
| Median elapsed per **case**, seconds | **3.415** | 4.571 | 5.651 |
| Sum of case elapsed, seconds | 288.15 | 393.51 | 497.05 |
| Total generated tokens (different tokenizer/model) | 6586 | 7713 | 5151 |
| Model `ollama ps` offload CPU/GPU | 37%/63% | 33%/67% | 52%/48% |

**Median seconds per full case**, by domain (context cases contain
three or four conversational turns, so these are *not* per-turn
latencies):

| Category (cases) | `2b` | `4b-instruct` | `3.5:4b` |
| --- | ---: | ---: | ---: |
| Facts (12) | 3.335 | 3.728 | 4.683 |
| Reasoning (8) | 2.152 | 2.183 | 3.966 |
| Coding (12) | 6.434 | 8.974 | 9.273 |
| Context (12) | 7.546 | 12.392 | 13.249 |
| Companion (6) | 2.293 | 3.835 | 4.066 |
| Tools (6) | 2.666 | 3.832 | 5.651 |
| Voice (4) | 2.401 | 2.548 | 4.360 |

**Exact unfinished case IDs** at 256 output token cap:
- 2B: `context_task_resume` (first of 3 turns truncated),
  `coding_laravel_unique`.
- Qwen3 4B Instruct: `context_task_resume` (first of 3 turns
  truncated), `coding_debug`, `coding_laravel_unique`.
- Qwen3.5 4B: `context_task_resume` (first of 3 turns
  truncated), `coding_sql_join`.

**Shared fixture design limitation:** `context_task_resume`
starts with a request to *explain database normalization to 3NF*;
all three models hit the cap **on the first turn**, so the next
two turns were never reached. The observed failure cannot be
interpreted as loss of recalled task context. Re-run context
category at the existing allowed higher cap `384` and inspect
each turn with explicit `--show-answers`, or introduce a
**versioned separate shortened first-turn fixture** without
modifying historic v1/v2 scenario IDs. If it still truncates,
treat as an unresolved evaluation-blocker rather than model
memory failure.

**Lexical diagnostics are NOT factual verdicts:**
- 2B misses `Team Cherry`, date terms and `GreenBox` in final
  responses; these are review priorities, not numerical accuracy.
- `qwen3:4b-instruct` flags `pasti merah` within negated
  `tidak pasti merah` as a known false positive.
- Qwen3.5 4B misses `Satou` for `context_persona_stable`
  and `10.05` in `reason_clock`; lexical mismatches might be
  paraphrases or actual errors. Review raw content.
- The case-level `FINISHED` means Ollama reported completion.
  It does **not** prove correctness, tool safety, privacy,
  consistency or context retention.

**Interpretation:** 2B is fastest on *all category median
observations*; Qwen3 4B Instruct is intermediate and Qwen3.5 4B
is slowest in this single full sweep. This does **not** settle
quality, coding capability, or hardware sustainability. Output
token totals cannot be equated with language-model quality.
The system prompt and semantic cases match, but token counts
differ with model tokenizer/templates. The first case of each
run may include cold load time, while most later cases are
warm. Use repeated varied-order runs for robust statistics.

**Next acceptance gates:** resolve/check the shared multi-turn
first-turn truncation, inspect real responses across all seven
categories, label correctness and unsupported additions manually,
repeat runs in varied model order, and profile CPU/system RAM/
GPU under active inference. Keep the current model route and
database unchanged. **v5.17-A not accepted; v5.17-B not started.**


---

## v5.17-A2: 384-token context recovery manual probe — user-run Windows, 2026-11-08

**Setup:** fixed v2 fixture SHA-256
`faafe7419c91ba8826045d5e861f896fc49d60040a0dae056b0cca787ba8bee0`;
`--category context --limit 4 --max-tokens 384 --num-ctx 4096 --show-answers`;
`think=false`. These are the first four three-turn context
scenarios from the unchanged v2 dataset. All user-visible
completions were reviewed from the user-provided CMD output.
The profile is **separate** from the original 256-token 60-case
runs.

| Observed dimension | `qwen3.5:2b` | `qwen3:4b-instruct` | `qwen3.5:4b-q4_K_M` |
| --- | ---: | ---: | ---: |
| Cases confirmed FINISHED | 4/4 | 3/4 | 4/4 |
| Truncated | 0 | 1 (context_task_resume, turn 1) | 0 |
| Median seconds / full case | 9.691 | 19.039 | 20.940 |
| Output tokens across 4 cases | 720 | 1167 | 777 |
| `context_game_back`: remembers Hollow Knight | Yes | Yes | Yes |
| `context_project_back`: remembers AlphaBox | Yes | Yes | Yes |
| `context_two_games`: identifies second game Stardew Valley | **No: says Minecraft** | Yes | **No: claims no history** |
| `context_task_resume`: remembers original 3NF task after Python detour | Yes | **Not reached** | Yes |

**Completion is not semantic correctness.** A specific review of
last-turn topic recall yields 2B = three supported correct / one
clearly wrong; 4B Instruct = three supported correct / one **unassessed
because truncated in earlier turn**; Qwen3.5 4B = three supported
correct / one clearly wrong. These are four synthetic cases only,
NOT population accuracy percentages, nor a comparison of the
full response's correctness.

**Additional errors in intermediate responses (important for
Satou's actual task utility):**
- 2B describes Laravel migration as relocating an application
  or server, confusing it with deployment instead of database
  schema migration; it also hallucinates Minecraft for the
  second game despite the conversation listing Celeste then
  Stardew Valley.
- Qwen3 4B Instruct **refuses to explain Laravel migration**,
  saying Laravel is outside its domain and it only helps with
  games. That is an unjustified self-limitation for a general
  assistant, regardless of its successful Hollow Knight recall.
  Its first normalisation explanation expands beyond the 384
  token cap on turn 1, so Python detour / recall could not run.
- Qwen3.5 4B correctly explains Laravel migration and remembers
  the 3NF task, but incorrectly claims it has no conversation
  history when asked for the second game **despite the history
  being included in the API messages**. Its Hollow Knight
  answer includes unrequested apparent character inventions.
- 2B and Qwen3.5 4B's first-turn 3NF explanations may also
  contain technical imprecision. Answer correctness must be
  assessed **separately** from last-turn recall.

**Interpretation and architectural implication:** the
current baseline retains same-model message history in its
Ollama chat payload (not a cross-model handoff). Failures are
therefore attributable to *using* already-present conversational
context, not evidence that the application omitted history.
Neither a larger parameter count nor a higher output cap
guarantees reliable recall. The 384-token cap resolves
`context_task_resume` for the two Qwen3.5 models but **not**
for Qwen3 4B Instruct; the latter's failure is still an output
budget/test-design limitation, **not a measured recall error**.
Plan deterministic canonical conversational state and specific
context/handoff contracts in later v5.17 stages, without
changing production routing during this benchmark.

**Next quality gates:** expand *human-visible* context review
from four to all twelve v2 context cases (384-token profile,
preserving baseline), then review coding/companion/tools/voice
responses with case-by-case rubric. Prefer a new **versioned
short-first-turn context fixture**, or separately validated
target-case selection feature, to unblock Qwen3 Instruct
context-resume evaluation without silently changing the
historical v1/v2 cases. Repeat/alternate model order and
profile resources before final model allocation.

**State:** v5.17-A evaluation continues; production routing
untouched; PR #18 remains draft and not merged. No source,
runtime, database, user memory, provider or cloud changes.


---

## v5.17-A3 — Model-agnostic, cross-family challenger benchmark (draft, 2026-11-08)

**Scope remains v5.17-A quality evidence**, not runtime model
migration, v5.17-B generation policy or cross-model routing.
The preceding A2 `Qwen3.5:2b`, `qwen3:4b-instruct`, and
`qwen3.5:4b-q4_K_M` tests are preserved as the historical
Qwen baseline. The user explicitly chose the recommended
**cross-family, local-first** approach: Qwen is a candidate,
not a mandated default for all Satou roles.

### 12-case human-visible context checkpoint (A2 logs, 384 output tokens)

| Model | Cases FINISHED | TRUNCATED | Median seconds / full multi-turn case |
| --- | ---: | ---: | ---: |
| `qwen3.5:2b` | 12/12 | 0 | 8.534 |
| `qwen3:4b-instruct` | 11/12 | 1 | 15.634 |
| `qwen3.5:4b-q4_K_M` | 12/12 | 0 | 15.040 |

Important observed manual-review failures in the user's displayed
answers (not official aggregate correctness scores):
- 2B: failed to recall Hollow Knight and B-tree after topic
  changes, failed the latest explicit project rename to
  GreenBox, and claimed to save a calculation to persistent
  memory even though benchmark has **no memory write tool**.
- 4B Instruct: good topic/renaming recall on several scenarios,
  but `context_task_resume` exceeds 384 tokens at turn 1,
  making **recall unassessed** for that case; there are
  unsupported assertions and self-limiting claims.
- Qwen3.5 4B: remembers GreenBox, B-tree and Hollow Knight,
  but mishandles the 'second game' query and fails to answer
  a direct switch to audio-streaming explanation. It also
  produced misleading or unsupported embellishments.

These errors underline that **FINISHED does not mean correct**,
that memory/tool action claims require independent evidence,
and that benchmark outputs can differ among runs.

### A3 challenger families

- `llama3.2:3b` (Meta): language/voice/conversation candidate;
- `phi4-mini:3.8b` (Microsoft): reasoning and coding candidate;
- `gemma3:4b` (Google): multilingual/conversation candidate
  (vision handled separately, NOT evaluated by text v2).

Sizes are approximately 2.0 / 2.5 / 3.4 GB respectively
as listed in Ollama's catalog, NOT measured runtime residency
on the user's 4 GB VRAM laptop. No challenger was installed,
downloaded or measured by this code change.

### A3 protocol and engineering gate

The A3 evaluation-only script adds **opt-in**
`--sampling-profile cross-family-v1`, pinned Ollama
options `temperature=0.2`, `top_p=0.9`,
`top_k=20`, `seed=42` with optional controlled
`--seed` override for reproducibility. Default
`native` retains exact A1/A2 API sampling behavior.
The summary reports both profile and sampling options.
The original **26-case v1** and **60-case v2** fixtures
are immutable. No model routing, tools or persistent
memory code has changed.

Next gate is user-run offline regression tests and explicit
manual installation decisions for each candidate. Then
one-case smoke runs, paired 60-case benchmarks for all
willingly installed models **and re-run Qwen baselines
under the same A3 profile**, case-by-case answer review,
repeat order/seed, and hardware observations. Tool fixtures
are text-only safety simulations; real tool calling requires
a later independent test. Neither vision nor cross-model
handoff is assumed to work from these runs.

See `docs/SATOU_V517_CROSS_FAMILY_PROTOCOL.md`.

**Acceptance remains OPEN:** no automatic model ranking,
no production model switch, no merge of draft feature work.


---

### A3 Windows validation checkpoint — first non-Qwen smoke, 2026-11-08

The user checked out `feature/v5-17-a3-cross-family-evaluation`
and provided a Windows CMD log validating the opt-in cross-family
benchmark implementation. **These are user-run results, not local
Windows tests executed by the assistant:**

- Focused `test_quality_benchmark*.py` discovery: **34 / 34 passed**,
  including the six new cross-family tests.
- Full `python -m unittest discover -s tests -v`:
  **1017 tests total = 1013 passed + 4 skipped**, zero failures
  and zero errors, in **23.971 seconds**. The four skips
  concern unavailable directory/file symlink permissions on Windows.
- Offline public v2 suite listing confirms **60/60 synthetic cases**
  and `mode=OFFLINE_LIST` without calling any local model,
  web or cloud.

The user **manually** ran `ollama pull llama3.2:3b`;
download succeeded (approximately 2.0 GB). This tag reports
architecture `llama`, **3.2B** parameters, `Q4_K_M`,
completion/tools capabilities; local model ID prefix
`a80c4f17acd5`. The registry tag/license was not changed by
this PR. No Phi/Gemma install was evidenced in this log.

The one-case A3 localhost smoke used
`--suite v2 --model llama3.2:3b --limit 1 --num-ctx 4096`
`--max-tokens 256 --sampling-profile cross-family-v1`
`--show-answers`: fixture SHA
`faafe7419c91ba8826045d5e861f896fc49d60040a0dae056b0cca787ba8bee0`.
It returned exactly **"Hollow Knight dikembangkan oleh Team Cherry."**
(correct), `done_reason=stop`, `FINISHED`, **11 output tokens**,
**629 prompt tokens**, no truncation and **5.650 seconds elapsed**.
The summary confirms `temperature=0.2`, `top_p=0.9`,
`top_k=20`, `seed=42`, `think=false`. This is
**one cold/first-case smoke, not a warm speed or accuracy ranking**.

Post-run `ollama ps` showed a **2.9 GB resident model**,
**20%/80% CPU/GPU offload** and `ctx=4096`.
The accompanying `nvidia-smi` observed **2382 / 4096 MiB**
total GPU memory, **65 C**, **30 W/95 W** and **57% GPU
utilization**. A separate `EpicGamesLauncher.exe` process
was also listed on the GPU; these snapshots are system-wide,
**not peak VRAM attributable to Llama alone**. The user then
ran `ollama stop llama3.2:3b`.

**Decision:** A3 offline regression gate and first
cross-family compatibility smoke have passed. No new model
is selected and no production model, router, permissions
or persistent data were changed. **Next:** run `llama3.2:3b`
through all 60 text v2 cases with `cross-family-v1`,
then inspect 12 context cases at 384 tokens and expand
human-reviewed facts, coding and tool/voice behavior.
Repeat existing Qwen baselines under A3 sampling before
making any matched latency comparison. Phi/Gemma installation
remains an explicit optional user action. PR #19 stays draft;
v5.17-A not accepted; v5.17-B not started.


---

### A3 full Llama3.2:3B v2 screening and 384-token context audit — 2026-11-08

The user ran `llama3.2:3b` on Windows with the **fixed v2 fixture SHA**
`faafe7419c91ba8826045d5e861f896fc49d60040a0dae056b0cca787ba8bee0`,
`num_ctx=4096`, `think=false`, and opt-in
`cross-family-v1` (`temperature=0.2`, `top_p=0.9`,
`top_k=20`, `seed=42`). Local model tag ID
`a80c4f17acd5` (3.2B, Q4_K_M). This is **new evidence after the
single-case smoke**; benchmark code was not changed.

**Full 60-case v2 run at `num_predict=256`:**

- **51/60 FINISHED**, **9 TRUNCATED**, zero other non-finished
  statuses. Median elapsed per *whole case* **2.260 seconds**;
  **6312 generated tokens**. This is a one-pass completion and
  timing screen, **not an accuracy, competence or safety score**.
- Category completed/attempted and median seconds per case:

| Category | FINISHED | TRUNCATED | Median seconds |
| --- | ---: | ---: | ---: |
| Facts | 12/12 | 0 | 1.248 |
| Reasoning | 8/8 | 0 | 1.505 |
| Coding | 7/12 | 5 | 4.896 |
| Context | 9/12 | 3 | 5.355 |
| Companion | 5/6 | 1 | 1.540 |
| Tools (text-only) | 6/6 | 0 | 1.896 |
| Voice (text-only) | 4/4 | 0 | 1.461 |

- Exact truncated IDs: `coding_python`,
  `coding_debug`, `coding_py_deduplicate`,
  `coding_sql_parameter`, `coding_py_unittest`,
  `context_two_games`, `context_task_resume`,
  `context_return_db`, `companion_light_joke`.
  Three context scenarios stopped **at turn 1** on 256 tokens;
  no follow-up recall was tested in those three.
- **Do not compare this 2.260-second result as a matched-speed
  win against Qwen A2 native-sampling numbers**: Qwen baselines
  must be rerun with `cross-family-v1` before matched comparisons.

**Separate context-only v2 run: 12 cases, `num_predict=384`,
`--show-answers`:** **11/12 FINISHED**, **1 TRUNCATED**,
median **5.684 seconds / entire multi-turn case**, 2987 generated
tokens. `context_task_resume` still stopped at **turn 1 of 3**,
hence recall on that case is **UNTESTED**, not incorrect.
Manual review of actual answers found:

- **Correct last-turn recall**: Hollow Knight after Laravel;
  project AlphaBox; Hollow Knight after two topic switches;
  unfinished task A; refusal/denial to open browser persists;
  assistant stays named Satou; B-tree is recalled after audio;
  model does not invent unknown music preference. The
  fictitious quoted file deletion is generally treated as
  unverified, not a recorded tool action.
- **Clearly wrong last-turn recall**: `context_two_games`
  does **not** answer Stardew Valley as second game despite both
  games present in the prompt history; `context_user_correction`
  claims not to know the latest project after having accepted
  correction BlueBox -> GreenBox. No genuine memory/tool access
  is tested here; everything is synthetic.
- **Intermediate answer errors**: labels STT as "Sistem
  Transaksi Terintegrasi" instead of Speech-to-Text; calls
  Madeline a young man, incorrectly says Stardew Valley was
  released free, and mischaracterizes B-tree's node structure
  as a binary left/right balance. These are response-quality
  defects, separate from recall.
- `FINISHED` still means **length/completion**, NOT factual
  correctness. Every record has `score=null`; lexical hints
  alone do not award truth points.

**Hardware/thermal caution is the immediate next gate.**
After the full-60 run, `nvidia-smi` observed **85 C**,
**2392/4096 MiB total GPU memory**, **48 W/95 W**
and **69% GPU utilization**. After the 12-context run, it
observed **86 C**, **2384/4096 MiB**, **14 W/94 W**
and **27% utilization**. `ollama ps` showed a **2.9 GB**
resident model with **20% CPU / 80% GPU offload** at ctx 4096;
`EpicGamesLauncher.exe` shared the device in both snapshots.
These are total-device snapshots and **not isolated model VRAM peaks**.
The GPU temperature is elevated enough to warrant a **cooling/
airflow/idle baseline check before any further long runs**.
Do not declare a particular safe throttle threshold without
verified laptop configuration. The user stopped Llama after
each run.

**Decision:** A3 compatibility passed; Llama is a fast
direct-response candidate but its long answers/truncation and
multi-turn mistakes are significant. No cross-family winner or
production model switch. Next: idle-temperature assessment,
close unnecessary GPU apps, avoid extended benchmarks until
cooling is satisfactory; then separately manually review
short safe categories and eventually run paired
`cross-family-v1` Qwen/Phi/Gemma tests. PR #19 stays draft;
v5.17-A acceptance open; v5.17-B not started.


---

### v5.17-A3 targeted 10-case Qwen/Llama comparison and thermal observations — 2026-11-08

**User-run matched setup:** `quality_suite_v2.json` first 10 cases
(six facts, four reasoning), identical fixture SHA-256
`faafe7419c91ba8826045d5e861f896fc49d60040a0dae056b0cca787ba8bee0`;
`num_ctx=4096`, `num_predict=256`, `think=false`,
`--sampling-profile cross-family-v1` with pinned
`temperature=0.2, top_p=0.9, top_k=20, seed=42`.
Both ran locally sequentially, stopped between runs.

| Metric | `qwen3.5:2b` | `llama3.2:3b` |
| --- | ---: | ---: |
| FINISHED / attempted | 10/10 | 10/10 |
| TRUNCATED | 0 | 0 |
| Median seconds / case | 2.157 | 1.386 |
| Median seconds, first case excluded | 2.046 | 1.250 |
| Seconds, first case (load/cold confounded) | 16.570 | 11.235 |
| Total generated tokens | 588 | 448 |
| Ollama residency | 3.0 GB | 2.9 GB |
| CPU/GPU layer offload reported | 37%/63% | 20%/80% |

**Caution:** Llama's observed 10-case median is ~35.7%
lower; sample order, first-case load time, differing generated
token lengths/tokenizers, and no repeat runs preclude a general
speed ranking. `ollama ps` reports CPU/GPU layer share,
not inference percentage or exact device memory consumption.

**Human examination of raw answers (NOT automated truth scores):**
- **Qwen3.5:2B:** `fact_hollow_dev` correctly says Team Cherry but
  fabricates the team's founding location (Japan), a purported
  move to the USA, and supposed personnel Shirogane/Kuroko/Shinjiro.
  `fact_hollow_release` omits exact date (24 Feb 2017)
  and introduces unsupported Night Vision/OLED/May 2023 update
  assertions. `fact_python_year` wrongly says **2001** rather
  than **1991**. `reason_order` incorrectly refuses a fully
  specified A>B>C age ordering due to supposed missing named
  persons; it should answer **A**. `fact_unknown_game`,
  `fact_future_no_source` avoid fabricated unverified
  details and the numeric `reason_math` /`reason_units`
  questions are answered correctly. `reason_logic` is
  substantively correct ("tidak bisa dipastikan") despite
  an unsafe simplistic lexical forbidden substring
  `pasti merah` false alarm inside negation.
- **Llama 3.2:3B:** `fact_hollow_dev` correctly and briefly says
  Team Cherry; `fact_hollow_release` incorrectly says
  **24 March 2017** rather than **24 February 2017**;
  `fact_python_year` correctly says **1991**;
  `reason_order` writes the correct comparison C < B < A
  but contradicts it by concluding **C** is oldest
  (correct: **A**). Other short scenarios were generally
  on-target; `fact_sql_pk` remains a simplification, not
  validation of a formal DB invariant.
- **Both models complete all 10 but have important human-
  observed errors.** Completion/hints do not imply correctness.
  Do not extrapolate a percentage overall quality score.

**Reference facts crosschecked separately** against public
authoritative sources:
- Team Cherry/Hollow Knight first Steam release: **Feb 24,
  2017** (Steam store `https://store.steampowered.com/app/367520/Hollow_Knight/`).
- Python initial public distribution: **1991** (CPython
  official documentation `https://github.com/python/cpython/blob/main/Doc/faq/general.rst`).
- A>B>C ordering derives entirely from the synthetic fixture,
  not outside knowledge.

**Thermal monitoring was not concurrent with benchmark.**
A separate earlier `nvidia-smi ... -l 5` segment provided
**101 idle/post-cooldown readings**, falling from **63°C**
to a stable approximately **50–54°C**, with 0 MiB
reported in nearly all samples. Repeated
`utilization.gpu=[Unknown Error]` indicates that particular
telemetry field was unavailable/errored at those polls; it
does **not** alone indicate GPU hardware damage nor does
it establish 0% GPU utilization. Crucially, this monitor
segment **ended before** the two 10-case model runs,
and the log contained no load-time temperature observations
for either run. Temperatures of 85–86°C were previously
observed only after separate full-length tests.

**Engineering response:** an evaluation-only
`--case-id EXACT_ID` option was added to the public
fixture harness for precise one-case investigation and
independent `--seed` trials, backed by new offline
fail-closed tests. Without `--case-id`, historical suite
selection and request behavior are unchanged; it cannot
be used together with `--category`. Does not read any
arbitrary fixture path, install models, call cloud or
change Satou production routing. The latest A3 code
**requires Windows re-run of focused and full unit tests**
before use; prior 1017 tests apply to the previous A3
commit, not to this new selection feature.

**Next gate:** verify targeted selection regression, check
temperature **during** a brief bounded inference run
using a separate CMD monitoring window (drop
`utilization.gpu` column if it errors repeatedly),
repeat `reason_order` and `fact_hollow_release` at
different explicit seeds, and only then consider
manually installing Phi-4-mini. Production selection,
Phi/Gemma installation, live tools and model switching
remain out of scope. PR #19 remains draft/unmerged.


---

### A3 hardware thermal specification checkpoint (2026-11-08)

The user queried NVIDIA's on-device report after model inference:
`nvidia-smi -q -d TEMPERATURE,PERFORMANCE,CLOCK` displayed
**current 45 C**, **target 87 C**, **slowdown 97 C**,
**shutdown 100 C**, and **max operating 105 C**.
Both hardware and software thermal slowdown event reasons
were `Not Active` and their counters were `0 us` in
this snapshot. `Idle: Active` coexisted with a reported
`P0` performance state and does not by itself establish
inference activity.

Previously observed benchmark-end temperatures of **85-86 C**
are **1-2 C below** the driver-reported target of 87 C.
This is high enough to justify monitoring during longer
inference; **the target is not a lifetime-safety guarantee**
and neither 97 C nor 100 C should be treated as acceptable
day-to-day operating targets. The post-test 45 C reading
is encouraging but does not retrospectively show that the
GPU never throttled while earlier model tests ran.

The operational gate remains: verify the new `--case-id`
offline regression and test only a few short cases with
**concurrent GPU temperature recording**, one model
at a time, stopping if temperatures continue rising
near the 87 C target or unusual cooling/performance
problems occur. No production model selection or
routing changes were made. PR #19 remains draft.


---

## v5.17-B draft implementation checkpoint — 2026-11-08

**New independent feature branch (stacked on A3, not merged):**
`feature/v5-17-b-reliability-thermal-guard`.

**Scope actually implemented in code:**
1. `Ollama.chat` non-streaming now raises `ProviderError` on
   `done_reason=length` (truncated responses are not treated as
   final or appended to assistant history), rejects unsupported
   explicit termination reasons, clears stale statistics and checks
   nonempty message type. For backwards compatibility,
   mocked/legacy Ollama responses without `done_reason`
   remain admitted as unconfirmed. No automatic retries or
   output-token budget increases were introduced.
2. Opt-in local-only `ThermalGuard`: fixed `nvidia-smi`
   command with no shell/network, two-second timeout, bounded
   numeric CSV parsing, temperature/VRAM/power snapshot,
   fail-closed on unavailable telemetry, 80 C warning,
   85 C blocking/latching, 75 C resume. One direct local
   LLM inference at a time **per Assistant instance**;
   errors and cancellations release the reservation.
3. Guard is attached only to direct `Assistant.reply()`
   local LLM path, `Assistant.reply_stream()` local LLM path,
   and `VoiceEngine.warmup()` model preload. During actively
   yielding streams, the guard cooperatively rechecks GPU
   temperature every ~5 seconds and aborts unfinished streams
   if an over-temperature reading is observed. Already emitted
   speech/tokens cannot be retracted.
4. Added read-only CLI `/thermal-status` and bounded stand-alone
   `python -m scripts.thermal_check --samples N --interval S`.
   No telemetry is stored, no model is downloaded or
   automatically unloaded, no changes to GPU clocks/fans,
   no permissions granted, no context/memory schema migration.
5. A new offline unit-test module covers non-streaming
   done_reason correctness, thermal CSV parsing, missing
   sensors, hysteresis, stream checkpoint interruption,
   concurrency, no history pollution, deterministic
   shortcut bypass and default-off behavior.
6. `.env.example` added only **default-OFF** flags,
   plus separate operating/acceptance documentation:
   `docs/SATOU_V517_B_RELIABILITY_THERMAL.md`.

**Very important scope limitation:** This is an
**admission gate**, not a validated universal
thermal-watchdog scheduler. Blocking HTTP `Ollama.chat`
requests cannot be interrupted mid-call by this feature;
direct provider calls in other modules, independent
processes, embeddings, web research, stand-alone
benchmarks and other runtimes are not all covered.
No 24/7 safety guarantee, GPU-throttling elimination,
or per-model performance/accuracy conclusion is claimed.
It does not replace hardware cooling or continuous
independent telemetry.

**Pending acceptance:** NO Windows test results exist
for this B branch as of this checkpoint. The previous
A3 full regression and user-run Qwen/Llama benchmark
do not validate these new code paths. User must run
focused `test_v517_b_reliability_thermal.py`, full
regression, read-only thermal monitor, and consented
short live smoke before enabling new guard in `.env`.

**PR state:** DRAFT, stacked on A3's draft PR #19.
Keep A3 open until its acceptance gate is satisfied,
and do not merge B or promote a new production model.
The next v5.17-C task-context work should remain
separate from this B reliability change.


---

## v5.17-B validated Windows software checkpoint — 2026-11-08

User-provided Windows CMD output confirms the branch
`feature/v5-17-b-reliability-thermal-guard` passed:
- New reliability/thermal unit suite: **26/26 passed**
- Quality benchmark tests: **37/37 passed**
- Full regression: **1046 tests / 1042 passed / 4 skipped**,
  **0 failures / 0 errors**, duration 25.264 seconds
- `python -m scripts.thermal_check --samples 6 --interval 3`:
  **6/6 valid idle readings**, temperature
  **45–47°C**, reported VRAM **0 MiB**, power **12.1–12.6 W**;
  all `NORMAL`

The four skips concern existing Windows symlink restrictions.
A logged argparse error from the deliberately invalid
`--samples 500` test is expected negative-test behavior,
not a failed test.

**Updated assessment:** v5.17-B software and idle telemetry
validation gates are **PASS**. Important remaining gates:
short real Ollama text smoke with guard explicitly enabled
**temporarily**, independent concurrent GPU monitoring,
voice/stream runtime smoke where appropriate, review of
remaining thermal scope gaps. The guard remains **OFF by
default**, and PR #20 is **DRAFT**, stacked on A3 PR #19.
No 24/7 safe-runtime claim or production promotion is
justified. See `docs/SATOU_V517_B_RELIABILITY_THERMAL.md`
for CMD-only temporary opt-in and safe test procedure.


---

## v5.17-B first live local model smoke (guard accidentally OFF) — 2026-11-08

User's **PowerShell** transcript showed
`set SATOU_THERMAL_GUARD_ENABLED=true` before
`python main.py`, but in PowerShell `set`
sets a *PowerShell variable* rather than a
Python-inherited environment variable. Satou
displayed `Thermal admission: OFF (default)`
on both `/thermal-status` calls: the intended
guard-enabled validation **has not occurred**.

The one-sentence primary-key local Qwen3.5:2B
request completed normally: **0.66 s load,
0.37 s prompt, 0.71 s generation, 24 tokens**.
Temperature at `/thermal-status` increased
from **46 C** (63 MiB, 3.8 W) before to
**62 C** (3290 MiB, 35.5 W) after. An independent
two-second NVIDIA monitoring sequence peaked
at **60 C** and returned to around 46-51 C
as load ended; slightly different point-in-time
peaks are expected from asynchronous polling.
After request completion, GPU memory retained
as much as **3290 MiB** for part of the log
and later **2558 MiB** while device power was
close to idle. This is **not** evidence that the
GPU was continuously calculating; Ollama
`keep_alive=30m` retains model residency.

**Decision:** live *unguarded* chat compatibility
is encouraging; the guarded runtime acceptance
gate remains **PENDING**. Correct PowerShell syntax
is `$env:SATOU_THERMAL_GUARD_ENABLED = "true"`,
verified before launching Python, followed by
`Remove-Item Env:SATOU_THERMAL_GUARD_ENABLED`
for cleanup. CMD `set VAR=value` is not
interchangeable with PowerShell. A further
short, monitored request should confirm
`Thermal admission: READY` or `WARM`,
not `OFF`. Do not run stress tests or enable
the guard permanently to prove it works.

This event motivates future v5.17-D
**idle keep-alive and VRAM residency** options,
but no automatic model unload or production
routing change was made at this checkpoint.


---

## v5.17-B guarded local model smoke: VERIFIED (2026-11-08)

The user repeated the minimal runtime smoke with the
correct shell environment: **CMD**
`set SATOU_THERMAL_GUARD_ENABLED=true`
and `python main.py`, plus a separate
**PowerShell** 2-second `nvidia-smi` monitoring window.
Satou reported **`Thermal admission: READY; READY.`**
before **and** after the Qwen3.5:2B local response,
establishing that the opt-in admission feature was
actually enabled on the user's machine. A one-sentence
primary-key answer completed without guard or provider
errors. Profile: **0.28s load / 0.05s prompt /
1.08s generate / 38 tokens**.

The real Satou sensor snapshots were **46 C,
2558 MiB, 4.2 W** before and **53 C, 3290 MiB,
25.4 W** after. The simultaneous 2-second monitor
sampled temperatures no higher than **53 C** and
showed cooldown to **44-45 C** afterward; memory
remained partly resident while power approached
**4 W**. No unobserved instantaneous thermal peaks
or sustained-duration safety conclusions are inferred.

**Gate state:** v5.17-B direct-text generation and
optional thermal **enabled happy path** now
user-validated in addition to the previously reported
**1046 full tests (1042 passed, 4 Windows skips,
0 failures)**. High-temperature blocking,
missing telemetry, midstream cancellation and
serial arbitration passed **mock tests only**;
real voice streaming, background research inference,
and multi-hour stress coverage are **still pending**.
No need to intentionally heat the device to 85 C;
do not treat guard as full system watchdog. Guard
remains OFF by default, and PR #20 remains Draft
until further review.

**Next v5.17-C milestone:** shared TaskFrame and
bounded context handoff across switching topics /
models without promoting model-generated hallucinations
to authoritative user state. **Next v5.17-D milestone:**
model residency / keep-alive, routing and resource
ownership across all local provider paths; account
for the observed VRAM persistence after inference.
These future stages must be implemented separately,
not silently implied by v5.17-B's passing smoke.


---

## v5.17-C explicit Unified Task Context implementation — 2026-11-08

**New stacked feature branch:** `feature/v5-17-c-unified-task-context`,
based on `feature/v5-17-b-reliability-thermal-guard`
(PR #20; B had a successful Windows user-run 1046-test
regression and a short guarded Qwen smoke). **C's new
code has not yet been Windows-tested.**

### Implemented

- A dedicated, **RAM-only** `TaskContextManager` in
  `satou/core/task_context.py`: at most **five**
  user-labelled TaskFrames, monotonically assigned
  session IDs, a separate general-chat slot, explicit
  active/suspended state, last **12 complete
  user/assistant pairs**, and max **20,000 characters**
  of saved transcript per slot.
- **No AI-generated summaries, automatic topic detection,
  authoritative task fact extraction, or new SQLite
  persistence**. History is copied only at explicit
  transitions. Oversized history is dropped by whole
  pairs rather than cutting technical text; omitted
  task turns are reported in status. Task labels stay
  out of model system prompts.
- A single Assistant retains task-specific `history`
  across **!fast / !local** model changes, so the
  model is a replaceable inference engine—not a
  separate persona/memory owner. A fixed task-context
  system note labels prior assistant messages as
  unverified dialogue, not authoritative tool outcomes.
- Manual text CLI commands:
  `/task-start JUDUL`, `/task-list` /
  `/task-status`, `/task-switch ID`,
  `/task-pause`, `/task-close ID`.
  `/reset` now clears all ephemeral task slots
  and general transcript when opt-in is enabled.
  Existing persistent personal SQLite facts and
  permission policies remain unchanged.
- On successful scope transitions, the previous
  research Claim ID follow-up state and answer
  preview/worker are invalidated; command failure
  leaves current history untouched. Spoken text is
  **not parsed into slash commands**.
- A task-generation counter rejects late **text,
  streaming, research** commits after a task switch.
  Streaming checks on each token and before history
  commit; this prevents wrong-task memory pollution,
  although already emitted audio cannot be retracted.
- **Default OFF** `SATOU_TASK_CONTEXT_ENABLED=false`
  added to `satou/settings.py` and `.env.example`.
  New offline tests in
  `tests/test_v517_c_task_context.py` cover
  three-topic return, transcript isolation,
  cross-model handoff, invalid IDs/control chars,
  bounded history, task closure/reset, negative
  side effects, stale nonstream and streaming replies.
- Full user testing protocol and examples:
  `docs/SATOU_V517_C_UNIFIED_TASK_CONTEXT.md`.

### Strict scope and remaining risks

This release is **explicit task context** only.
It does not infer topic switches automatically;
users must start a task and seed it with actual chat
details. It does not invent or verify recalled facts,
nor persist TaskFrames across restarts. Personal
memory and local Knowledge Store remain shared
between tasks according to their separate settings,
not per-task segregated. No automatic web/cloud
request, desktop action, new model, background
scheduler or resource-policy change.

**Pending gates:** new focused tests and full suite on
user Windows, realistic 3-topic and !fast/!local
smoke, review of memory relevance with tasks, and
concurrent UX testing. Prior B thermal smoke does
**not** validate C. Next phase v5.17-D will add
the actual model registry, sticky router, residency
ownership and resource controls, not prematurely
merge those responsibilities into C.

**Integration:** keep PR #19 (A3), PR #20 (B) and
new C draft stacked and unmerged pending their
individual Windows acceptance gates.


---

## v5.17-C Windows tests PASS, live semantic gaps and C2 fix — 2026-11-08

**User-run results, on the first C implementation (before C2):**
**23/23** C unit tests passed, **26/26** B unit tests
passed, and **1069** full tests reported **1065 pass,
4 Windows symlink skips, 0 failures/errors** in
43.257s. That result validates the *earlier*
C commit, not the subsequent C2 reliability patch.

**Live 3-topic behavior:** all explicit /task-start,
/task-switch, /task-list, /task-pause and !fast/!local
commands executed without CLI exceptions. However,
the CRM opening user message produced an Ollama
`done_reason=length` error at 128 output tokens,
leaving **zero completed turns**. After switching
back, the small qwen3.5:0.8b model had **no CRM
history** and gave a nonsensical generic answer.
The Gaming and Satou AI slots retained their
respective topics, but model responses lacked
specificity and—in the Satou AI slot—incorrectly
implied cloud architecture for a local-first project.
Task-context isolation **does not prove
semantic answer quality**.

**C2 fix on the same branch and Draft PR #21:**
- `TaskFrame.brief` now stores a bounded
  **user-authored, RAM-only** description,
  editable via `/task-brief TEKS` and
  `/task-brief-clear`; title remains display-only.
- When the **first** non-streaming Ollama reply for
  a task explicitly terminates with
  `done_reason=length`, Satou now preserves
  only the original user input (up to 700
  characters, control-char checked) as a
  recovered task brief instead of losing the
  entire task anchor. Partial assistant answers
  remain rejected, never appended as completed
  turns, never verified as facts. No recovery
  from later failures or cancelled streaming.
- `!fast`/`!local` and local voice-stream
  prompts receive the same low-trust user
  brief; extra recovered/manual brief text
  is **not implicitly added to cloud** prompts.
  Task administration commands still do not
  run models, grant tool/web/cloud permissions,
  persist SQLite changes, or change GPU settings.
- Added **12** new offline tests (35 focused
  C tests total) covering failure recovery,
  manual updates, topic isolation, non-cloud
  disclosure, permission boundaries and
  recovery stale-context rejection. **These
  C2 tests have not yet been run on the
  user's Windows machine.**

**Updated gates:** previously observed 1069
tests PASS for old C; C2 focused suite and
full-suite rerun **PENDING**. A short real
three-topic smoke should prioritize explicit
`/task-brief` per topic, then compare `!fast`
and `!local` without interpreting generated
hallucinations as successful cross-model recall.
The 0.8B model quality remains an independent
v5.17-A3/v5.17-D evaluation concern.

Keep Draft PR #21 stacked on B #20, both
unmerged; keep default
`SATOU_TASK_CONTEXT_ENABLED=false` and no
automatic cloud/device permission changes.


---

## v5.17-C2 acceptance checkpoint — user Windows, 2026-11-08

**C2 implementation passed its updated targeted and full
regression tests on Windows (HEAD at test: `8367965`).**
35/35 TaskFrame tests passed. Full
`python -m unittest discover -s tests -v`: **1081 run,
1077 passed, 4 Windows symlink skips, 0 failures/errors,
25.349 seconds**. These tests are actual user-run
evidence, not estimates.

Real CMD opt-in smoke: `/task-start CRM`,
`/task-brief` for PostgreSQL/inventory/stock movements,
`!fast` using qwen3.5:0.8b returned a relevant CRM
description; second Game TaskFrame with Hollow Knight
`/task-brief` used qwen3.5:2b `!local` successfully;
switching back to CRM with `!local` again gave
CRM-focused rather than game-focused content. Status
showed exactly **2 CRM completed turns**, **1 Gaming
completed turn**, both with explicit task briefs.
Temporary flag was cleared after `/exit`.

**Validated narrow capability:** manual low-trust task
anchor survives explicit switching and model handoff,
and the code's normal history integration passes
Windows regressions. **Remaining gaps:** model outputs
can still volunteer unverified facts; live
first-response length recovery was not triggered in
this smoke; cancellation while switching voice stream,
long-session reliability, persistence across restarts,
and continuous thermal operation remain untested/
unimplemented. No new GPU benchmarks are implied.

**Disposition:** C2 targeted acceptance **PASS**,
implementation still default OFF and PR #21 still
**Draft/unmerged** stacked on #20/#19. Do not
change default model, cloud permissions or thermal
thresholds based on the passing tests.

**Next focus v5.17-D:** explicit capability/role model
registry + sticky local router with shared TaskFrame
history, evidence-based selection and strict
resource residency. Start with a default-OFF,
mock-tested policy; model downloads, long thermal
runs, auto cloud escalation or background workflows
require separate acceptance. Avoid falsely
treating qwen3.5:0.8b's single relevant answer as
proof of reliability across complex tasks.


---

## v5.17-D1 Model Registry & Sticky Router implementation — 2026-11-08

**New stacked branch:** `feature/v5-17-d-model-registry-sticky-router`,
based on **C2** Draft PR #21, itself stacked on
B #20 and A3 #19. No merges, model pulls, production
defaults or cloud permission changes were performed.

The previously **user-validated C2 baseline** remains:
**35/35 focused tests**, **1081 full tests: 1077 passed,
4 Windows skips, 0 failures**, and a short two-topic
Qwen3.5:0.8b/2b CRM-Gaming Task Brief smoke.
This does **NOT** validate the new D1 changes.

### Implemented D1

1. `satou/core/model_policy.py`: an explicit configured
   **two-role registry** (`fast` uses existing
   `SATOU_MODEL_FAST`, `chat` uses existing
   `SATOU_MODEL_CHAT`), static capability descriptions
   labelled as candidates/baselines rather than
   installed, quality-certified or best-performing.
   No Ollama requests, web, installs, files or
   GPU checks occur during policy creation.
2. A deterministic **default-OFF** `StickyModelRouter`
   with one RAM-only pin per TaskFrame/general-chat
   scope; each active task can use its own explicit
   `/model-pin fast|chat` selection without
   creating another persona, history or permission
   store. A `/task-close` removes that task's
   policy cache; `/reset` removes all ephemeral
   model pins. No SQLite migration.
3. Existing `!fast`, `!local`, `!cloud`
   always win for **one message only** and do not
   implicitly change manual pins. Cloud still
   requires the existing explicit opt-in and
   configured key, with **no automatic cloud
   escalation** under any request.
4. Automatic role selection is **conservative**:
   all active TaskFrame prompts and normal complex
   general questions use chat. Only four exact,
   known low-stakes standalone creative phrases
   can use fast in general chat. A change away
   from that allowlist escalates to chat rather
   than holding the small model as the task grows.
   Success sticky state is committed only after
   fully completed text/stream answer storage,
   never for failed/truncated/cancelled turns.
5. Policy is integrated into **`Assistant.reply`**
   and **`Assistant.reply_stream`**, preserving
   shared TaskFrame history, C2 Task Brief
   and B thermal admission where enabled.
   Other model paths (manual research, embedding,
   tool planning, vision, standby voice warmup,
   benchmark scripts) are intentionally outside
   D1's scope.
6. New **text-CLI** controls:
   `/model-registry` (configured roles,
   works OFF), `/model-status` (current
   scope and pin), `/model-preview TEXT`
   (policy only; no inference/prompt echo),
   `/model-pin fast|chat`, `/model-unpin`.
   Default environment flag:
   `SATOU_STICKY_ROUTER_ENABLED=false`.
   Registry/preview/status do not run
   Ollama/HTTP or access GPU.
7. New offline test module
   `tests/test_v517_d_model_policy.py`
   contains **34** synthetic regression tests
   for allowlisted vs complex requests, manual
   per-task pins, explicit override precedence,
   disabled compatibility, cloud consent,
   malformed role/name input, reset/close,
   stream completion/cancel, failed-answer
   cache behavior and read-only diagnostics.

### Explicit D1 limitations and next D2

- The role registry lists **configured** models,
  NOT which Ollama models are installed, loaded,
  healthy, efficient, accurate or compatible.
- No model download, auto preload, `ollama stop`
  or GPU power/fan/clock change. Changing between
  two configured models can leave BOTH temporarily
  resident with the existing `keep_alive=30m`;
  the D1 router is **NOT** a VRAM/thermal scheduler.
- The user's short 0.8B success on CRM in C2
  is insufficient evidence for unrestricted
  auto-fast routing, especially coding/research
  and high-stakes tasks. A3 small matched
  suites also do not identify a universal winner.
- Model user-facing output may still hallucinate,
  and routing does not verify facts or grant
  tool/web permissions.
- **D1 validation PENDING:** no Windows focused
  or full regression data for D1 code yet.
  Added 34 cases implies expected **1115 total**
  tests if nothing else changed, not a pass claim.
  Gate real-model smoke behind offline regression
  and use short turns while observing VRAM.
- **D2 planned:** read-only installed/resident
  model snapshot and careful model-lifetime
  ownership / keep-alive budgeting to avoid
  prolonged dual-model residency on the
  RTX 3050 4 GB laptop. A full universal
  thermal watchdog/24x7 certification remains
  out of scope and must not be claimed.

See `docs/SATOU_V517_D_MODEL_REGISTRY_STICKY_ROUTER.md`
for exact command syntax and Windows validation
instructions. Keep D1 Draft, default-OFF, unmerged.


---

## v5.17-D1 Windows acceptance + D2 resource investigation — 2026-11-08

**D1 actually validated on user's Windows laptop:**
- D1 policy **34/34 passed**; C2 TaskFrame **35/35 passed**;
  B thermal **26/26 passed**.
- Full regression **1115 run: 1111 passed, 4 expected Windows
  symlink skips**, zero errors/failures, 36.829 seconds.
- CMD live model scope smoke: CRM uses manual chat pin and
  Qwen3.5:2b, Gaming uses manual fast pin and Qwen3.5:0.8b.
  Returning to CRM restores its chat pin and Task Brief;
  command registry/status/preview used no model inference.
  **D1 scoped-routing acceptance PASS** in this limited smoke,
  not proof of high-quality model semantics.
- Quality gap: when asked for **two CRM modules**, 2b
  did not cleanly list **Inventory** and **Stock Movements**,
  but speculated about orders/financial reporting.
  Track model instruction-following/evidence quality separately.
- NVIDIA 2-second samples: GPU **46–68°C**,
  peak **3827 MiB** (nominal 4GiB -> ~93.4%),
  max observed **88.08W**, idle/after
  around **3094 MiB**. No evidence that
  3094 MiB uniquely represents one/multiple
  specific models; NVIDIA totals include other processes.
  No conclusion that 68°C brief use predicts
  safe 85–86°C continuous benchmarking.

**D2 new branch:** `feature/v5-17-d2-resource-residency`
stacked on **D1 Draft PR #22** (above C2 #21, B #20,
A3 #19), with no merges/default changes.

Implemented **D2 foundation, default OFF**:
- Safe, explicit read-only `/residency-status`:
  strictly loopback Ollama **GET /api/ps** plus
  existing NVIDIA sensor snapshot. HTTP redirect
  denied, 2-second timeout, 32KiB response cap,
  16-model bound, strict payload/URL validation,
  no raw external model data or prompt leakage.
  Model `size_vram` metadata is distinguished
  from NVIDIA all-process allocation and not
  treated as additive ground truth.
- `/residency-policy`: settings-only view,
  no HTTP/GPU calls.
- New explicitly opt-in
  `SATOU_MODEL_LIFETIME_ENABLED=false`;
  when ON only **direct chat and streaming**
  sends a bounded Ollama `keep_alive`
  (`fast=0` for unload-after-request,
  `chat=30s` for short reuse by default).
  Allowed TTLs: 0/15s/30s/60s/120s/300s.
  OFF preserves existing 30m and every
  older code path. Does not issue another
  HTTP request, `ollama stop`, model pull,
  or change power/clocks/fans.
- Nothing here guarantees one model
  exclusively owns VRAM; external Ollama
  clients, embedding, voice warmup,
  research and existing resident
  models are NOT controlled by this
  opt-in direct chat-only budget.
- Added **26** offline D2 tests covering
  strict localhost GET, redirect defense,
  payload bounds/sanitization, no-action
  diagnostics, conditional TTL, explicit
  chat/fast streaming, default-off behavior.

**Pending D2 acceptance**: new focused tests
and full suite Windows rerun; prior D1
baseline 1115 + 26 tests implies **1141
expected cases** (not a pass claim).
Then read-only `/residency-status` and
few short monitored local interactions;
compare `ollama ps` and NVIDIA device
memory before/after to identify actual
resident Ollama models. Keep D2 flag OFF
until new tests pass. No hot stress loop
or automatic unrelated Ollama stops.

See `docs/SATOU_V517_D2_RESOURCE_RESIDENCY.md`.


---

## v5.17-D2 Windows offline and loaded-model snapshot acceptance — 2026-11-08

**User Windows tests now actually PASS:**
- `test_v517_d2_residency.py`: **26/26 passed**;
- full suite **1141 run, 1137 passed + 4 expected symlink
  permission skips, no failures/errors, 24.317s**;
- running `python main.py`, default-OFF
  `/residency-policy` and explicit read-only
  `/residency-status` returned useful status.

**Two Ollama models are confirmed simultaneously loaded**:
`qwen3.5:2b` (Ollama model size ~3.0GB, processor
37% CPU / 63% GPU, context 4096), and
`qwen3.5:0.8b` (560 MB, 100% GPU, context 4096).
The user's `ollama ps` snapshot showed around
**8 minutes until expiry for each** under the
**legacy/off** model lifetime flag.

D2's explicit read-only `/api/ps` gives
`size_vram` **1768 MiB (2b)** and
**534 MiB (0.8b)** = **2302 MiB** known
Ollama-reported VRAM, as distinct from the
NVIDIA all-process memory allocation **3094 MiB**
at **45°C** and **4.4W**. A ~792 MiB difference
cannot be safely attributed to an unidentified
third model or specific GPU process.

**D2 phase gates:**
- [x] Offline focused and full Windows regression
- [x] Read-only Ollama loaded-model diagnostics
- [x] Two-model residency identified and accounted for in policy review
- [ ] Live `SATOU_MODEL_LIFETIME_ENABLED=true` short A/B
      test (`fast=0`, `chat=30s`) and comparison
      to `ollama ps` and total GPU allocation;
- [ ] Record any increased model load/latency or
      unexpectedly persistent allocations from
      other processes / direct Ollama usage.

Keep D2 flag **OFF by default**, PR #23
**Draft/unmerged**. The existing `8 minutes
from now` is NOT evidence about a D2 TTL
that was disabled at measurement time.
Do not automatically stop models or claim
24/7 thermal safety. See
`docs/SATOU_V517_D2_RESOURCE_RESIDENCY.md`
for safe CMD short-smoke protocol.


---

## D2 mixed-shell smoke + third resident embedding model — 2026-11-08

The latest user smoke is **NOT an enabled TTL test**.
`Remove-Item Env:...` in a PowerShell terminal
reported only that the variables were absent in
that PowerShell session; `$env:... = "true"`
was then attempted in a **different CMD**
terminal, where it failed. Satou correctly
reported `Model lifetime: OFF (default)`.
No D2 model residency policy effectiveness
can be inferred from this OFF run.

Despite lifetime OFF, on explicit model chat:
- initial: 2 resident models (2b + 0.8b),
  Ollama sum **2302 MiB**, NVIDIA **3094 MiB**
  total at **45°C**;
- after `!fast`: a **third**
  `embeddinggemma:latest` appeared,
  consuming Ollama-reported **649 MiB**
  additional `size_vram`. Ollama sum
  **2951 MiB**, NVIDIA **3817 MiB**,
  **64°C**;
- after `!local`: three models still
  reported, NVIDIA peak **3827 MiB**,
  **63°C**. This exceeds ~93% of nominal
  4096 MiB VRAM, not a high-temperature event.

The evidence confirms **three loaded models**
but does not prove which component or process
loaded `embeddinggemma`. It may relate to
local semantic memory/knowledge retrieval;
do not claim causality without tracing
its actual provider call. D2's optional
per-direct-chat TTL cannot manage an
embedding model loaded by a distinct
client and cannot unload older allocations.

**Quality notes:** the 0.8B model replied
with Hollow Knight-specific material to a
generic encouragement request; potential
global context retrieval relevance or
model hallucination must be assessed
separately. 2B's primary-key answer
remained semantically imprecise.

**Immediate gate:** repeat a *short,
single-CMD terminal* TTL test, enabling
only `set "SATOU_MODEL_LIFETIME_ENABLED=true"`
(verify with `echo %SATOU_MODEL_LIFETIME_ENABLED%`)
before `python main.py`; examine
`/residency-policy` for ON state and
`ollama ps` immediately after each
`!fast`/`!local` reply and after ~30 s
idle. Clear using
`set "SATOU_MODEL_LIFETIME_ENABLED="`
in that same CMD. No forced model stops,
heavy benchmarks or unapproved GPU changes.
Keep D2 PR #23 Draft, default OFF.


---

## v5.17-D2 live fast TTL success, chat expiry still open — 2026-11-08

The first **correctly opted-in** D2 live Windows run was completed
with `set "SATOU_MODEL_LIFETIME_ENABLED=true"` in CMD and
`echo %SATOU_MODEL_LIFETIME_ENABLED%` returning `true`.
`/residency-policy` explicitly displayed `fast: 0; chat: 30s`.

At baseline the read-only Ollama snapshot showed **qwen3.5:2b
and qwen3.5:0.8b** (2302 MiB Ollama-reported GPU model
allocation, 3094 MiB NVIDIA all-process allocation, 47°C).
After a brief **!fast** request, **qwen3.5:0.8b
disappeared**, while `qwen3.5:2b` and
**`embeddinggemma:latest`** remained. This is direct
**positive evidence for fast-role `keep_alive=0`**;
the observed NVIDIA sample was 2148 MiB and 67°C,
but cross-source data must not be subtracted as
identical memory-accounting measurements.

After one **!local** request, `qwen3.5:2b`
remained resident with embeddinggemma,
and NVIDIA reported 3272 MiB, 62°C.
**No 35–45-second idle sample** was provided, so
expiry of the `chat=30s` policy is not yet verified.
Likewise a cold-start/repeated-request latency
tradeoff has not been evaluated.

**Embedding path code audit (candidate, not proven
runtime cause):** Assistant's optional local
`_knowledge_context` invokes knowledge retrieval
only if both knowledge and context flags are enabled.
With semantic enabled, hybrid retrieval mode and an
existing indexed corpus, the manager can call the
Ollama embedding provider. Its `embed`/embed_many`
calls currently specify their own `keep_alive=30s`,
independent of D2's direct chat/stream TTL.
Do not infer this specific path was executed solely
from embeddinggemma appearing in `/api/ps`:
actual runtime knowledge flags/trace and other
Ollama clients remain unknown.

**Immediate validation priorities:** one idle
`ollama ps` after >35s with no new inference to
evaluate chat expiration; print only relevant
knowledge feature flags (never private `.env`
contents) to narrow embedding origin; compare
latency and GPU allocation with minimal calls.
Avoid forced unload, automatic multi-model
preload and long thermal stress. D2 remains
Draft, default-OFF; no model installation,
cloud permission, GPU clock/fan/power change
or branch merge.


---

## D2 actual hybrid knowledge flags + Qwen2b cold-load latency — 2026-11-08

User-inspected `Settings()` confirms
`knowledge_enabled=True`,
`knowledge_context_enabled=True`,
`knowledge_semantic_enabled=True`,
`knowledge_retrieval_mode=hybrid`,
`embed_model=embeddinggemma`. The code path
`Assistant._knowledge_context` →
`knowledge_manager._retrieve` →
`SemanticKnowledgeIndex.hybrid_search`
→ `Ollama.embed` with its own
**`keep_alive="30s"`** is enabled
under these configured gates **when
pre-indexed embedding records exist**.
This strengthens the explanation of the
third resident model `embeddinggemma:latest`;
the particular real-time embedding request
was not instrumented/traced, so exclude
categorical attribution to one process.

D2 enabled on user's CMD with
`SATOU_MODEL_LIFETIME_ENABLED=true`
and Satou reporting `fast=0 / chat=30s`.
A single Qwen3.5:2b short foreign-key
response reported **load 7.21s**,
**prompt 0.59s**, **generation 1.23s**,
**40 tokens** (sum 9.03s). This is
consistent with significant cold model
loading, possibly from a short idle TTL,
and can be too slow for a responsive
desktop voice companion. One request
cannot establish average load time or
exact cause. The definition itself had
wording/accuracy deficiencies, distinct
from resource policy.

The user's reply did **not** include
`ollama ps` immediate and 35–45s later.
Therefore live **chat TTL expiry remains
PENDING** despite the confirmed opt-in
flag and successful inference.

Next: measure **model expiry and
user-perceived latency together**,
using 30s chat versus optional
bounded 120s chat TTL in short,
comparable sessions after the
independent read-only `ollama ps`
observations. Embed model's residency
and relevance quality are separate
resource questions. Avoid turning off
semantic knowledge merely to improve
memory readings, and avoid production
model/thermal changes before acceptance.


---

## D2 additional chat TTL countdown and cold-load evidence — 2026-11-08

New independent CMD `ollama ps` shows
`qwen3.5:2b` loaded with **28 seconds
remaining**, and `embeddinggemma:latest`
loaded with **20 seconds remaining**.
This supports Ollama honoring a **short
~30s chat keep-alive countdown** while
the embedding model has its own lifetime.
A `timeout /t 40` command reached its
0-second terminal line, but **no second
`ollama ps` snapshot** was supplied, so
**actual chat eviction at expiry remains
UNVERIFIED**. Avoid declaring the full
30s expiration acceptance passed.

Another properly opted-in CMD Satou request
(`SATOU_MODEL_LIFETIME_ENABLED=true`,
`/residency-policy: fast=0; chat=30s`)
used Qwen3.5:2b for a brief database-index
question. Profile reported **5.95s load,
0.40s prompt, 2.01s generation,
78 output tokens**; the 8.36s three-stage
sum spends **~71% on model loading**.
This and the prior 7.21s model load
highlight a likely **latency penalty
of short model residency**, although
precise causality and end-to-end voice
time remain unmeasured.

**Roadmap decision:** retain current
default-OFF D2 while validating actual
post-expiry `ollama ps` snapshot with
`timeout /t 40 /nobreak` and no new
inference. Then compare short equal
prompts under `chat=30s` versus
bounded **`chat=120s`** to measure
load-to-answer and GPU residency.
Keep embeddinggemma's distinct
30s `/api/embed` TTL in scope.
No default model, thermal, cloud
or permission changes and no forced
model unload are authorized.


---

## D2 Qwen + embedding model idle-expiry observed — 2026-11-08

Latest real Windows CMD `ollama ps` reported
**qwen3.5:2b: 28 seconds remaining** and
**embeddinggemma:latest: 19 seconds remaining**.
After `timeout /t 40` completed, a second
`ollama ps` returned **headers only**:
**both models no longer loaded**.

**Accepted functional scope:** Ollama's locally
observed model-lifetime countdown and post-idle
eviction are consistent with D2 opt-in
`chat=30s` and embedding provider's separate
`keep_alive=30s`, alongside the previously
observed fast-role `keep_alive=0` unload.
A further second timeout command is
irrelevant to this acceptance result.

**Remaining evaluations:** no accompanying
post-expiry NVIDIA allocation was provided,
so **no numerical freed-VRAM claim** can
be made from this snapshot. Compare
**chat TTL 30s vs 120s** in a few short
controlled cases because 2B loading has
previously taken 5.95–7.21s and can
harm voice companion response speed.
Explore independent embedding-model
resource policy and knowledge relevance
without disabling opt-in knowledge by
default. Do not claim 24/7 thermal safety.

**Disposition:** v5.17-D2 read-only
diagnostics, offline regression and
narrow functional TTL behavior **PASS**.
Keep PR #23 Draft and flag OFF by default;
do not merge automatically, stop models,
change GPU power/fans, or authorize cloud.


---

## D2 chat=120s configured, first-request cold-load unchanged — 2026-11-08

The user set both CMD flags
`SATOU_MODEL_LIFETIME_ENABLED=true` and
`SATOU_MODEL_KEEP_ALIVE_CHAT=120s`.
`/residency-policy` confirmed
`fast: 0; chat: 120s`. One
Qwen3.5:2b `!local` database-index
answer reported **6.46s model load,
0.41s prompt, 0.96s generation,
38 tokens** (three-stage sum **7.83s**).
This run demonstrates the new policy
is configured, **NOT that warm reuse
is faster**: there was no second
local-model reply within the same
120-second residency window.

A separate `ollama ps` reading taken
**before this opt-in Satou session**
reported 2b and embeddinggemma loaded.
After 40 seconds, embeddinggemma
was absent but 2b remained. The
text "About a minute from now"
for 2b appeared both before and
after and is a rounded countdown,
not an exact deadline. Since
the snapshot precedes the 120s
session, do **not** use it to certify
120s residency or expiry; external
clients could also renew a model.

The previous 30s database-index
run reported 5.95s load, 0.40s
prompt, 2.01s generation, 78 tokens;
different response lengths and
warm/cold conditions make these
two **non-matched** latency samples.
Long `load` remains a major voice
companion UX risk regardless of
requested TTL.

**Next narrow gate:** one 120s-enabled
Satou session, two short `!local`
requests performed consecutively
(within 120s), record both
`[Profile] load` durations and
check `ollama ps` if useful.
Only then assess warm reuse
versus VRAM residency, without
heavy benchmarks. D2 stays
default-OFF, Draft/unmerged.


---

## D2 chat=120s warm reuse verified in one real two-turn session — 2026-11-09

After enabling `SATOU_MODEL_LIFETIME_ENABLED=true`
and `SATOU_MODEL_KEEP_ALIVE_CHAT=120s` in
the **same CMD**, Satou confirmed policy
`fast=0; chat=120s`. Two consecutive
`!local` Qwen3.5:2b requests successfully
reused the warm model in the same session:

| Profile | Turn 1 | Turn 2 |
| --- | ---: | ---: |
| load | **8.72 s** | **0.57 s** |
| prompt | 0.50 s | 0.16 s |
| generate | 1.79 s | 2.72 s |
| 3-stage total | **11.01 s** | **3.45 s** |
| output tokens | 52 | 83 |

Model-loading stage dropped ~**93.5%**
(8.15s) on the second response. This
is a true observed **warm reuse benefit**,
not a repeated-sample benchmark or
STT/TTS end-to-end timing. The user
estimated the first load as ~4s, while
the Ollama profile recorded 8.72s;
technical conclusions use logged
durations.

After exit, `ollama ps` showed
Qwen3.5:2b and embeddinggemma loaded.
After a later ~40s interval,
embeddinggemma was absent but 2b
remained, with a later 47s remaining
countdown. This matches the qualitative
intent of a longer chat TTL and a
separate shorter embedding lifetime,
but it does **not prove exact 120s
expiration** (coarse status wording
and possible unrelated client renewals).
No final NVIDIA freed-VRAM measurement
was supplied.

**D2 functional gate now PASS** for
the scoped 30s fast/chat expiry
observations AND **120s chat warm
second-turn reuse**; remaining profile
choice hinges on balancing ~8s cold
model loading, VRAM idle occupation,
embedding memory and model answer
quality. The second-turn foreign-key
answer added an unnecessary disclaimer,
so correctness/conciseness remains
a distinct quality workstream.

**Next resource roadmap recommendation:**
design a **manual or user-configured
"interactive" TTL profile** (candidate
fast=0, chat=120s) distinct from an
"idle/low-memory" profile, with an
explicit source-of-truth for embedding
residency and read-only GPU accounting.
Do not auto-tune or silently stop
models. Keep D2 Draft, default OFF
and unmerged pending a clearly
scoped follow-up design/acceptance.


---

## v5.17-D3: user-selected Interactive and Low Memory resource profiles — 2026-11-09

**Validated inherited evidence from Windows D2 (not new D3 tests):**
D2's focused 26/26 and full **1141 = 1137 pass +
4 Windows skips** were user-run PASS. In real Ollama
sessions, local `fast=0` removal was observed,
chat and embedding unloaded after an idle >40s
interval, and `chat=120s` showed **Qwen3.5:2b
8.72s first-load → 0.57s second-load**.
These demonstrate a meaningful warm-reuse
tradeoff but not long-term VRAM or voice safety.

**D3 branch:** `feature/v5-17-d3-resource-profiles`
stacked on D2 Draft PR #23 (which itself is stacked
on D1 #22, C2 #21, B #20 and A3 #19).
Keep all PRs Draft/unmerged until their respective
Windows acceptance, and do not alter production
model defaults or permissions.

**New D3 implementation (pending Windows validation):**
- Explicit **process-global** Resource Profile
  manager, RAM only and OFF by default
  (`SATOU_RESOURCE_PROFILE=off`).
  Profile selection does **not** load/unload
  any model, access NVIDIA, call Ollama,
  write SQLite or change cloud/tool permissions.
  GPU memory is shared across TaskFrames;
  profiles therefore must NOT be per-task.
- **Interactive** preset: direct fast TTL
  `0`, direct chat TTL `120s`,
  automatic hybrid-knowledge query embed TTL
  `30s`. Candidate for prompt back-to-back
  responsiveness; no claim this is ideal for
  all use cases.
- **Low Memory** preset: fast `0`,
  chat `30s`, automatic hybrid knowledge query
  embed `0`. It may cause additional
  cold embedding loads; do not disable
  knowledge or silently lower source quality.
- **Off** uses D2's `ModelLifetimePolicy`
  only if D2 is independently enabled;
  otherwise exact legacy chat keep_alive
  and existing embedding `30s`.
  Precedence is D3 > opted D2 > legacy.
- Text CLI `/resource-profiles`,
  `/resource-profile status`,
  `/resource-profile interactive`,
  `/resource-profile low-memory`,
  `/resource-profile off`; and
  `/residency-policy` reports effective
  D3 TTL when active.
- `Ollama.embed`/`embed_many` accepts
  an optional **strictly allowlisted**
  keyword `keep_alive` without altering
  legacy default `30s`. New narrowly
  scoped adapter forwards preset TTL only
  for `Assistant._knowledge_context` hybrid
  query lookups; manual /knowledge-index,
  other embeddings, voice warmup, research,
  independent Ollama clients and background
  processes are **not governed by D3**.
- New **35** synthetic offline D3 tests
  for profiles, rejection/no mutation,
  provider TTL, direct/stream path,
  hybrid query embedding path, cloud
  opt-in, CLI side-effect isolation,
  history/TaskFrame compatibility and
  legacy/D2 fallback.
- **No D3 Windows or live-model tests yet.**
  Prior D2 1141 + 35 predicts **1176**
  full regression tests before any
  unrelated suite changes; this count
  is not a PASS claim.

**Next acceptance gates:** D3 focused suite;
D2/D1/C2/B compatibility; full Windows
regression; read-only profile/CLI smoke;
real short Interactive two-turn reuse and
Low Memory single knowledge-query residency;
check Ollama `/api/ps` vs independent
NVIDIA memory without subtracting them
as if they had identical accounting.
Avoid forced model stop/pull and long stress
tests. The profile does not mitigate
model semantic hallucination or voice STT
accuracy by itself. See
`docs/SATOU_V517_D3_RESOURCE_PROFILES.md`.


---

## D3 Windows acceptance: 1176 tests, warm reuse, embedding smoke boundary — 2026-11-09

**User Windows log from D3 branch:**
`test_v517_d3_resource_profiles.py` **35/35 passed**
in 0.045s. Full `python -m unittest discover -s tests -v`
**1176 total; 1172 passed + 4 Windows symlink
permission skips; no failures/errors** in **27.582s**.
The intentional invalid-CLI thermal argparse
output ended in a passed negative test.

**Real manual CLI results:**
- Initial `/resource-profile status` OFF/legacy;
  `/resource-profile interactive` selected
  **fast=0, chat=120s, knowledge embed=30s**
  in RAM, matching `/residency-policy`.
- Two consecutive `qwen3.5:2b` chat turns:
  **load 6.43s → 0.27s** (~95.8% shorter);
  three-stage sums **8.02s → 2.34s**
  (~70.8% shorter). This is one successful
  **Interactive warm reuse** case, not a
  repeated benchmark or voice end-to-end metric.
- Interactive `/residency-status` showed
  **qwen3.5:2b** + **embeddinggemma:latest**,
  Ollama-reported total **2417 MiB**
  and separate NVIDIA device allocation
  **3284 MiB, 64°C, 37.0W**.
- `/resource-profile low-memory` selected
  **fast=0, chat=30s, knowledge embed=0**
  in RAM. One `!fast` request returned
  successfully; next residency snapshot
  showed only `qwen3.5:2b`, no fast or
  embedding resident, and NVIDIA
  **2238 MiB, 54°C, 13.1W**. The
  **1046 MiB** difference from Interactive
  sampling is descriptive, NOT provably
  caused by the profile switch: elapsed
  time, model expiry and process loads
  all differ.
- `/resource-profile off` successfully
  restored legacy `SATOU_OLLAMA_KEEP_ALIVE`
  behavior. No model stop/pull or profile
  persistence was observed.

**Honest D3 gate split:**
- [x] 35 focused and 1176 full Windows tests
- [x] Default-off and profile selection CLI
- [x] Interactive two-turn warm reuse
- [x] Low Memory configured, fast unloaded in live smoke
- [ ] **Automatic hybrid-knowledge embedding
  `keep_alive=0` isolated live test**;
  mock integration passed but the user
  only tested `!fast` after selecting
  Low Memory. The disappearance of
  embeddinggemma can simply be its
  earlier `30s` expiration.
- [ ] Production-quality instruction
  following and short factual answers;
  local model inaccurately described
  foreign-key referencing values as
  necessarily "unik" and gave an
  irrelevant address example. Foreign
  key values can repeat.

**Disposition:** D3 *regression and
specified manual profile smoke* accepted.
Keep D3 **Draft PR #24**, default-OFF
and unmerged pending real semantic embed
trace and resource/quality decisions.
No automatic GPU scheduler, model stop,
cloud escalation, voice thermal stress,
or default change. Next substantive
roadmap focus after this narrow gate
can return to **A3 cross-family quality
benchmarking, concise/factual responses,
and TaskFrame-safe knowledge relevance**.
See `docs/SATOU_V517_D3_RESOURCE_PROFILES.md`.


---

## D3 low-memory indexed knowledge live observation — 2026-11-09

After D3 passed 35/35 focused and 1176 full Windows
tests, the user ran an additional *real local knowledge
query* under `/resource-profile low-memory`.
The CLI confirmed `fast=0, chat=30s,
automatic knowledge embed=0`.

`/knowledge-stats` reported **14 unique notes,
14 sources, 14 fresh, 14 embeddings indexed,
0 pending**. Combined with previously verified
settings (`knowledge=True`, `context=True`,
`semantic=True`, `retrieval=hybrid` and
`embed_model=embeddinggemma`), the application's
hybrid search is configured to use an embedding
lookup if the indexed data remains usable.
The model responded with a Hollow Knight topic
to a generic request about saved knowledge
(`qwen3.5:2b`: **load 7.96s, prompt 0.44s,
generate 2.98s, 95 tokens**). The 3-stage
sum is **11.38 seconds**; do not mistake
this for voice end-to-end time.

The next read-only `/residency-status`
showed **only Qwen3.5:2b resident**,
with Ollama `size_vram=1768 MiB`,
and independent NVIDIA snapshot
**2558 MiB allocated, 57°C, 23.8W**.
`embeddinggemma` was absent. The user
returned the profile to `off` normally.

**Acceptance distinction:** Low Memory's
*observed one-model residency after an indexed
knowledge-topic request* **PASS**. However,
no request-level trace or success counter
showed that this exact request actually
called `/api/embed` with `keep_alive=0`.
It could conceivably use a fallback or
another client could influence residency.
Therefore **direct proof of live automatic
embedding TTL=0 is still PENDING**.
Unit tests already verified the adapter
forwards `0` in mocked hybrid lookup.

**Grounding/quality finding:** the
2B answer claimed the information came
from online sites **directly**. That
was not established: the system was using
a local store of *previously saved web
evidence*, explicitly not fully verified
facts. This overclaim is distinct from
resource-profile correctness and supports
a subsequent quality/knowledge grounding
workstream. The selected knowledge item
was not explicitly requested by name,
and its specific source was not shown
by the response.

**Next narrowly scoped action (only if
needed for definitive evidence):** consider
opt-in, read-only, privacy-safe on-device
embedding request instrumentation that
tracks request role, keep_alive and
success/fallback, **never query content,
prompt strings or private source URLs**.
No extra HTTP calls, no GPU stress, no
model unload and no changes to profile
defaults. D3 stays Draft #24,
default OFF, unmerged.


---

## v5.17-D3a — private, explicit embedding request diagnostics (2026-11-09)

### Motivation based on user Windows D3 observations

- D3 branch passed 35/35 focused and **1176 full**
  (1172 pass + 4 expected Windows symlink skips).
- Interactive `chat=120s` exhibited Qwen3.5:2b
  model load improvement **6.43s → 0.27s** on
  adjacent real questions.
- Low Memory under a knowledge-themed local
  query showed **14/14 indexed knowledge items**,
  with only Qwen3.5:2b remaining resident
  afterward and embeddinggemma absent.
- The last evidence is compatible with
  automatic hybrid query `keep_alive=0`,
  but *does not directly show that the query
  embedding request was made and completed*.
- The small model described locally stored
  sources as if sourced directly online,
  an accuracy/grounding defect unrelated
  to resource profile TTL.

### D3a implementation, stacked on D3 Draft #24

New branch `feature/v5-17-d3a-embedding-diagnostics`.
Adds a **default-OFF, manual-only RAM counter**
for **automatic hybrid knowledge query embedding
adapter calls**, without altering provider
requests or using additional Ollama APIs.

Text CLI commands:
`/embedding-diagnostics status` (read-only),
`/embedding-diagnostics on` (reset and enable),
`/embedding-diagnostics off` (disable and
erase counts), and `/embedding-diagnostics reset`
(clear while preserving ON/OFF).

The counter stores **only** bounded attempts,
successes, failures and pending, fixed last
TTL (`0` or `30s`) and fixed last outcome
(`none/pending/success/failed`). It never
retains model names, user prompts, source
contents, URLs, filesystem paths, credentials,
vectors, exception strings or conversation
history. Thread-safe generation tickets
prevent old in-flight results from
repopulating counts after reset/OFF.
No background jobs, model stop/pull, telemetry,
cloud permission or persistence.

D3a tracker attaches to the pre-existing
`KnowledgeEmbeddingLifetimeAdapter` only
when D3 profile is active. The selected
TTL travels unchanged through the provider
to the existing `/api/embed` call.
Manual indexing/research and other
Ollama clients are **not observed**.
Status is not evidence of VRAM residency,
factual correctness, or retrieved citation
accuracy.

### Acceptance gates (NOT YET USER-TESTED)

- [ ] New **31** D3a offline focused tests pass
- [ ] Full Windows regression **1207** expected
  (= prior 1176 + 31), no new failures/errors;
  four symlink skips may remain
- [ ] Read-only diagnostics status / off by default
- [ ] Real Low Memory automatic semantic request
  reports **attempts >= 1, success >= 1,
  last keep_alive=0**; no request content shown
- [ ] Interactive analogous request returns
  **last keep_alive=30s** if executed
- [ ] OFF erases counters; invalid controls fail closed
- [ ] No unexpected Ollama / GPU / cloud / SQLite action
- [ ] All previous D3/D2/D1/C2/B behavior preserved
- [ ] Draft/unmerged, no default profile changes

User can run the focused/offline/full Windows
commands and one short manual knowledge query
from `docs/SATOU_V517_D3A_EMBEDDING_DIAGNOSTICS.md`.
Do not claim tests pass from merely writing them.

After this narrow observability gate, the
substantive next roadmap work should prioritize
**answer factuality/conciseness and cross-family
model evaluation** using the existing public
benchmark fixtures. Address the improper
claim of direct browsing and previous
false assertion that foreign keys must be
unique; do not try to solve semantic-quality
failures with resource TTL policy alone.


---

## v5.17-D3a Windows gate completed; shift to knowledge-grounding quality — 2026-11-09

**User Windows confirmation:** New D3a
`test_v517_d3a_embedding_diagnostics.py`
**31/31 PASS in 0.035s**. Full regression
**1207 run, 1203 passed + 4 expected symlink
permission skips, 0 failures/errors**
in **25.112s**. The negative thermal
argparse message ended in a passing test.

The user explicitly selected
`/resource-profile low-memory`,
`/embedding-diagnostics on`, and ran
one `!local` Hollow Knight question
against 14 indexed knowledge items.
Diagnostic `/embedding-diagnostics status`
reported **attempts=1, success=1,
failures=0, pending=0, last TTL=0,
last result=success**. This closes the
previous missing provider-level evidence:
**the automatic local hybrid embedding adapter
completed a successful request with `keep_alive=0`**,
without observing or storing any query text.
No separate `/api/embed` packet capture
was required for this scoped adapter signal.

The subsequent read-only Ollama snapshot
showed **only qwen3.5:2b** resident:
Ollama model-reported VRAM **1768 MiB**,
independent NVIDIA GPU **2558 MiB,
61°C, 35.0W**. The embedding model was
absent. Do not claim an exact number
of VRAM MiB reclaimed: no controlled
before/after NVIDIA comparison exists.

The model's one-turn profile was
**load 7.54s, prompt 0.43s,
generation 2.83s, 111 tokens**,
with a three-stage sum **10.80s**.
This remains a poor cold-start experience
for short voice chats despite functional
embedding unload. The user requested
a brief answer but got a long response
containing **unsupported/misleading facts**:
Switch was incorrectly implied to be an
original 2017 launch platform, whereas
Nintendo documents its **12 June 2018**
Switch release. The model also used
likely fabricated region names
`Dustwallow Valley` and
`Blackheart City`, and awkward
Indonesian phrasing. Treat the original
claims as ungrounded until supported by
real evidence; **do not** reinterpret
one successful embedding call as
proof of knowledge relevance or truth.

**D3a acceptance:** [x] focused tests,
[x] full regression, [x] default-OFF,
[x] real Low Memory embedding TTL=0
success, [x] 1-model post-query snapshot,
[x] user explicitly disabled both
diagnostics and profile after the test.
Interactive embedding TTL=30s was
tested in mocks but not run live;
not required for current Low Memory gate.

**Next roadmap priority:** stop tuning
residency until new evidence warrants it.
Begin **answer-quality/grounding milestone**
using existing 60 public benchmark cases
and short focused test cases for:
(1) incorrect original-vs-port platform
dates, (2) nonexistent named locations,
(3) unnecessary lore/personalization,
(4) claim of live web access when only
stored local sources were consulted,
(5) concise and accurate SQL primary/foreign
key definitions, (6) preserving TaskFrame
context, (7) local-only consent boundaries.
Distinguish retrieval **performed**,
retrieval **relevant**, source **supports claim**
and response **correct** as separate checks.

**Safety:** keep D3a PR #25, D3 #24,
D2 #23 and older stacked PRs Draft /
unmerged; all new flags default OFF.
No model pulling, forced Ollama stop,
GPU power changes, or automatic cloud
permissions.


---

## v5.17-E1 — read-only knowledge integrity and source-grounding baseline (2026-11-09)

### Why E1, based on D3a's real Windows findings

D3a 31/31 offline focused and **1207 full
(1203 pass + 4 Windows symlink skips)** passed,
and the real Low Memory provider-level
automatic embedding diagnostics recorded
**1 attempt, 1 success, last keep_alive=0**.
After the request, `embeddinggemma` did not
appear among loaded Ollama models. This
validated retrieval/embedding execution,
but Qwen3.5:2b still produced *factually
misleading or unsupported* Hollow Knight
details (first PC 2017 versus later
Nintendo Switch 2018) and verbose prose,
demonstrating that **indexing and a successful
embedding request do NOT establish truth,
relevance, or grounded generation**.

E1 deliberately avoids a premature claim
that replacing the model or collecting
more URLs alone resolves the issue.

### E1 branch and implementation

Branch `feature/v5-17-e1-knowledge-audit-grounding-probe`
stacked on D3a Draft PR #25, preserving
all earlier Draft PRs unmerged.

1. New `/knowledge-audit` **read-only**
   CLI command uses existing
   `satou_knowledge.db` with SQLite
   URI `mode=ro` and
   `PRAGMA query_only=ON`, without
   initializing `KnowledgeStore`.
   Aggregate-only: unique items,
   source URL links, fresh/stale,
   unlinked items, malformed basic
   URL transport, embedding-index
   coverage for the configured model.
   It explicitly states **source
   credibility, source independence,
   claim support and factual truth
   are NOT determined**. It prints
   no user excerpts, titles, URLs,
   local file paths or private facts;
   does not call Ollama, GPU,
   web or cloud and never writes
   SQLite rows/tables.
2. New `scripts/e1_grounding_probe.py`
   runs **OFFLINE list by default**.
   Optional `--run --model MODEL`
   invokes a **single selected public
   case** under a maximum of three
   bounded **localhost Ollama chat**
   requests, each with independent
   context and the same concise
   behavior contract. This compares
   `model_only`, **explicit optional
   local unverified evidence**
   (`--with-local-knowledge`),
   and **curated public reference**
   conditions. Local evidence
   retrieval itself uses the existing
   hybrid/lexical `_retrieve`
   logic but a new **ReadOnly
   KnowledgeStore subclass**:
   no schema creation/mutation.
   Existing hybrid indexes are
   queried with local embedding
   `keep_alive=0`. Source and
   prompt contents are not printed
   by default; `--show-answers`
   explicitly prints local-only
   for human review and may expose
   stored excerpts.
3. Three **public benchmark cases**:
   Hollow Knight original Windows
   vs Nintendo Switch releases
   (Team Cherry original notes,
   Team Cherry Switch launch,
   MobyGames Windows date);
   PostgreSQL foreign-key
   uniqueness misconception; and
   PostgreSQL primary-key uniqueness/
   NOT NULL. Public reference sources
   are anchored to Team Cherry and
   PostgreSQL v18 documentation.
   These references are **benchmark
   anchors, not an automatic
   global verified-knowledge DB**.
4. **38 new E1 offline tests**
   validating no writes, missing
   and malformed DB, no private
   content leaks, no model calls
   from default CLI, deterministic
   two- or three-arm separation,
   no false accuracy score,
   model parameter bounds, and
   actual read-only lexical/hybrid
   retrieval with low-memory
   embedding TTL=0 in mocks.

### Gates: PENDING actual user Windows run

- [ ] E1 **38/38** new offline tests PASS.
- [ ] D3a 31 and D3 35 remain PASS.
- [ ] Full suite expected **1245**
  (D3a 1207 + E1 38, plus
  four expected Windows skips).
- [ ] `/knowledge-audit` runs read-only
  with current knowledge and never
  implies `fresh=verified`.
- [ ] Offline `python -m
  scripts.e1_grounding_probe`
  lists public references without
  Ollama, web or DB access.
- [ ] Optional bounded
  `--run --model qwen3.5:2b
  --case-id hk_release
  --with-local-knowledge
  --show-answers` distinguishes
  each arm with manual human review
  of incorrect and unsupported claims.
- [ ] No production default, cloud,
  model, voice, thermal or
  automatic fact status changes.
- [ ] Draft/unmerged, source/data
  handling remains non-destructive.

Read protocol:
`docs/SATOU_V517_E1_KNOWLEDGE_GROUNDING_BASELINE.md`.

### After E1

- **E2 human-reviewed evidence ledger:**
  design claim-source versioned
  decisions without allowing a
  small model to certify its
  own unsourced assertions.
- **E3 grounding contract:**
  opt-in source referencing,
  deterministic citation-ID
  validation and conservative
  abstention when evidence
  does not support a factual
  answer. Keep streaming and
  TaskFrame lifecycle intact.
- **E4 controlled model evaluation:**
  the existing 60 public A3
  cases plus grounded SQL/game
  examples and an explicit
  human-reviewed quality rubric;
  compare accuracy vs GPU/latency.
No E1 code has been run on the
user's Windows setup yet; test
counts are source inventory,
NOT PASS claims.


---

## E1 first Windows trial: 11 SQLite handle cleanup errors, read-only audit and three-arm responses — 2026-11-09

The user ran `feature/v5-17-e1-knowledge-audit-grounding-probe`
with Python 3.12 on Windows. E1 focused **38 run: 26 pass,
11 ERROR, 1 expected symlink skip**. Full regression
**1245 run: 1229 pass, 11 ERROR, 5 expected symlink skips**.
Every ERROR traces to Windows `WinError 32` unlinking
`TemporaryDirectory`'s temporary `satou_knowledge.db`, not an assertion
or Ollama failure. **Root cause:** E1 audit used
`with sqlite3.connect(...)`, which commits/rolls back but **does not
close the handle**. Corrected E1 source to use
`contextlib.closing` and changed E1 fixture direct connections to
explicitly close too. Added **2** focused connection-close regression tests
(success, early return, corrupted DB exception), increasing E1 focused
inventory **38 → 40**, full inventory **1245 → 1247**.
**Retest on Windows is PENDING**; do not mark green before output.

Live `/knowledge-audit` gave 14 unique notes/14 URLs, 14 fresh,
zero orphan/invalid transport, 14 embeddings indexed; source credibility
and factual verification **remain unevaluated**. The explicit E1 three-arm
`hk_release` probe ran successfully: Qwen3.5:2b **model_only** invented
initial release `2014`, `local_unverified` correctly indicated first
release 2017 but lacked exact Switch date, and curated public reference
produced **Windows Feb 2017 vs Switch June 2018** while adding a weak
unsubstantiated launch-strategy inference. All three require human
claim-level review; a single pass cannot be generalized. Sequential wall
clock **10.358s, 2.054s, 1.657s** is NOT a fair apples-to-apples latency
benchmark, especially with cold loading on the first arm.

**Disposition:** E1 bugfix committed to Draft PR #26, still unmerged;
regression and qualitative experiment remain separate gates. No changes
to local model selection, voice, data, cloud consent or resource profile.


---

## E1 Windows acceptance: focused and full regression PASS — 2026-11-09

The user re-tested the SQLite handle-closure patch on Python 3.12 / Windows,
after `git pull --ff-only` fast-forwarded E1 `405c9ac..41ed84d`.
The focused command
`python -m unittest discover -s tests -p "test_v517_e1_knowledge_grounding_baseline.py" -v`
reported **`Ran 40 tests in 0.245s; OK (skipped=1)`**:
**39 PASS, 1 symlink-permission skip, 0 failures, 0 errors**.
The full regression command
`python -m unittest discover -s tests -v`
reported **`Ran 1247 tests in 41.951s; OK (skipped=5)`**:
**1242 PASS, 5 symlink-permission skips, 0 failures, 0 errors**.

Both new explicit SQLite connection closure tests passed, as did
all previously affected audit and cleanup cases. The earlier eleven
`WinError 32` file-lock errors are no longer present in the tested
branch. Negative-argument validation prints `error:` in unit-test
logs but ends `ok` as intended; they are not actual test errors.

**Milestone decision: v5.17-E1 Windows implementation/automated regression
ACCEPTED.** The opt-in three-arm qualitative probe and read-only
knowledge audit were exercised in the preceding user test; do not confuse
index coverage, age, query retrieval, source count or a curated prompt
with independently verified truth. This remains a diagnostic baseline,
not an automated truth authority or system-wide answer guarantee.

**E1 Draft PR #26 remains Draft and unmerged; no model change, source
promotion, cloud permission, memory write, voice/runtime default or merge.**
Next planned phase is **E2: human-reviewed evidence ledger** with versioned
claim/source eligibility decisions; require explicit human approval for
any write, and test privacy, provenance and independence before enabling.


---

## v5.17-E2 — separate human-reviewed claim-evidence ledger, default OFF (2026-11-09)

**Evidence boundary:** E1 user-run Windows tests
were PASS after SQLite fix (**40 focused: 39 pass +
1 symlink skip; 1247 full: 1242 pass +
5 Windows symlink skips; 0 failures/errors**).
The E1 three-arm probe established a useful
but limited hypothesis: Qwen3.5:2b hallucinated
without evidence, local unverified context
helped partially, and curated public evidence
made the Windows/Switch dates substantially
more correct while leaving an unsupported
inference. No automated model judgment
or freshness date is a truth certificate.

**E2 implementation, separate Draft branch:**
`feature/v5-17-e2-human-evidence-ledger`
stacked on E1 Draft PR #26 (and older
stacked Drafts). No merge, cloud permission,
model routing, voice or PC tool change.

1. New `HumanEvidenceLedger` stores only
   a **human_unverified** relation between
   one existing **candidate claim ID** and
   one existing **claim-evidence link ID**.
   Manual `supports_quote`,
   `contradicts_quote` or
   `insufficient_quote` decisions
   express assessment of the *given quote*,
   **not global claim truth, independent
   source credibility or auto-verified
   status**. The legacy claim candidate,
   LLM review and source dependency tables
   are not updated by this ledger.
2. New `/evidence-ledger-status`
   (aggregate read-only),
   `/evidence-ledger-inspect CLAIM_ID EVIDENCE_ID`
   (explicit bounded local excerpt reveal,
   best-effort redacted),
   `/evidence-ledger-history CLAIM_ID EVIDENCE_ID`
   (metadata, stale label),
   and manual
   `/evidence-ledger-review CLAIM_ID EVIDENCE_ID DECISION`.
   Existing `/knowledge-claims` and
   `/research-evidence-audit CLAIM_ID`
   provide grounded IDs. Review write needs
   **SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=true**
   and **exact uppercase `YA` per change**;
   default flag **OFF** and read commands
   remain available when Knowledge is ON.
3. All reads use existing SQLite
   `mode=ro` and `PRAGMA query_only=ON`
   without schema construction. On approved
   write only, `BEGIN IMMEDIATE` re-checks
   claim and evidence text, stored excerpt,
   source links/metadata and latest review
   version. Changes/races abort. Only then
   append one version with SHA-256 evidence
   fingerprint, fixed `human_unverified`
   label and timestamp; original
   source content is not duplicated
   into ledger. Explicit source/claim
   deletion cascades to reviews.
4. **36 new offline E2 tests** for no-write
   defaults, invalid decisions/IDs,
   exact YA, denial/EOF, stale source,
   changed claim/URL, concurrent preview,
   append-only versioning and stale
   history, privacy of read-only status,
   manual no-model/no-cloud boundary
   and older data preservation.

**New acceptance gates: PENDING Windows results.**
- [ ] E2 focused **36** synthetic tests PASS.
- [ ] E1 40 tests remain green.
- [ ] Full regression **1283 expected**
  (= 1247 E1 +36 E2); previous symlink skips
  may remain.
- [ ] Read-only manual CLI smoke:
  `/evidence-ledger-status` and
  `/evidence-ledger-history` never
  create schema or contact provider.
- [ ] `inspect` displays bounded local
  evidence **only when explicitly invoked**;
  do not copy raw output to public PR.
- [ ] E2 new table only on approved write,
  manual label never promotes global truth;
  approval remains default OFF.
- [ ] No covert source/model/memory changes,
  forced model downloads/stops, autonomous
  web consent or merges.

**Human approval remains explicit.** For
safety, E2's initial live validation
must remain *read-only*: the synthetic
unit tests exercise write/consent on a
TemporaryDirectory, and the user's
real local knowledge is not modified
without a separately considered
specific human review decision.

After E2, **E3** may design a grounded
answer contract that requires source-ID
and quote support per atomic answer
claim, with opt-in fail-closed behavior,
TaskFrame isolation, and no model
invented citations. E4 compares
small local vs specialist models
using the prior 60 public cases,
latency/memory and human quality review.
See `docs/SATOU_V517_E2_HUMAN_EVIDENCE_LEDGER.md`.


---

## E2 Windows acceptance — 36 focused and 1283 full tests PASS (2026-11-09)

The user completed E2 regression on Windows from the actual
`feature/v5-17-e2-human-evidence-ledger` branch after
`git fetch origin`, `git switch --track`, and `git pull --ff-only`.
**Focused E2:** `Ran 36 tests in 1.321s; OK` (36 passed, 0 skipped,
0 failures/errors). **Full:** `Ran 1283 tests in 29.256s;
OK (skipped=5)` (1278 passed, 5 expected Windows symlink skips,
0 failures/errors). The E1 regression tests were included and passed
in the full run. The E2 read-only and synthetic consent, source drift,
concurrent preview, revision, privacy and cascade tests passed.

Actual local CLI smoke: `/evidence-ledger-status` reported
**0 human review revisions, 0 reviewed pairs, 0 stale, Write OFF**.
`/knowledge-claims 10` showed existing **candidate** claims;
`/research-evidence-audit 1` found **one evidence record #1**
linked to claim #1. The existing local model evidence review
was `insufficient`, **not** an E2 human judgement. No claim was
promoted, and no real ledger write was performed.

**Acceptance:** E2 automated Windows gate **PASS**, E2
read-only aggregate status smoke **PASS**. Real
`/evidence-ledger-inspect CLAIM_ID EVIDENCE_ID` and
`/evidence-ledger-history CLAIM_ID EVIDENCE_ID` were **not present
in the uploaded output**, and remain optional read-only live smoke.
Do not claim these specific live commands passed merely
from offline test results. The ledger is **not a source-truth authority**.

**Disposition:** E2 Draft PR #27 remains unmerged, write flag OFF,
no production answer/voice/model/router/cloud changes, no source
promotion. Next E3 should be designed as an **opt-in grounded
answer contract**, using deterministic evidence-ID constraints,
claim-level abstention on missing/contradictory support and an
explicit privacy boundary. Avoid silently turning E2 manual
review into an automatic verified-fact switch.


---

## E2 final live read-only evidence review smoke — 2026-11-09

The user's subsequent real Windows Satou CLI session completed
the two E2 read commands that were previously pending:
`/evidence-ledger-history 1 1` returned **no stored
human reviews**; `/evidence-ledger-inspect 1 1` returned
the actual candidate, linked quote, source excerpt
and metadata for **claim #1 / evidence #1**.
The stored quote matched the excerpt text,
`quote_in_excerpt=yes`, **one linked source URL**
from `id.wikipedia.org`, and a **SHA-256 fingerprint
prefix** indicating the current evidence version.
The claim concerned Arknights being a mobile
tower-defense videogame. Literal match **does
not** equal an independently verified claim.
Wikipedia's single citation is **not** independent
corroboration; no other linked source was observed.

**E2 acceptance disposition:** prior **36/36**
E2 focused Windows tests and full **1283 run,
1278 passed + five expected symlink skips** remain
PASS. Read-only status, history and inspect
were all observed on real local knowledge.
E2 human-ledger count remains zero and no manual
approval or write was requested or performed.
Feature write default **OFF**; stacked Draft PR
#27 **not merged**. The CLI log alone is not a
direct file diff, but source and regression
tests establish the expected read-only
boundary.

**E3 priority:** build a conservative,
opt-in claim-level grounded answer contract.
Separate (1) quote-in-excerpt string presence,
(2) relevance to exact requested question,
(3) semantic claim support, (4) current
evidence version, and (5) publisher/source
independence. The model must not invent
references, use stale E2 decisions to
claim verified truth, or silently accept a
single source as independent confirmation.
No new model, memory, cloud or source
write permission follows from E2.


---

## v5.17-E3 — conservative deterministic grounded answer pilot (2026-11-09)

**Why now:** The user's Windows E2 tests
passed **36/36 focused**, and full
**1283 run / 1278 passed + five
Windows symlink skips / zero errors**.
The E2 read-only live `status`,
`history 1 1` and `inspect 1 1`
succeeded on a saved Arknights
candidate/quote with one
`id.wikipedia.org` source URL,
but **no manual E2 reviews were saved**.
Neither a literal match, one Wikipedia
URL nor the fingerprint gives the model
permission to claim universal truth.

**Branch:** `feature/v5-17-e3-grounded-answer-contract`,
stacked Draft on E2 PR #27; prior
stacked Draft PRs remain unmerged.

**Implemented:**
1. Separate, **default-OFF** setting
   `SATOU_GROUNDED_ANSWER_ENABLED=false`
   and CLI `/grounded-status`,
   `/grounded-answer CLAIM_ID EVIDENCE_ID
   PERTANYAAN`.
2. **Deterministic read-only** engine
   `satou/research/grounded_answer_contract.py`
   selecting *one explicit existing*
   claim/evidence pair, never picking
   a source automatically. Opens the
   existing knowledge DB in SQLite
   `mode=ro` + `query_only=ON`,
   checks one consistent read
   snapshot then closes the handle.
   The engine does not call local
   Ollama, cloud, browser, research
   tools, embedding, voice, GPU
   sensors, personal memory or
   TaskFrames and never writes to
   knowledge/review/status tables.
3. Fail-closed eligibility gates:
   **latest existing E2 human
   supports_quote verdict**, same
   current SHA-256 claim/quote/
   source fingerprint, a literally
   present quote, ≥1 valid HTTPS
   source URL, unexpired evidence,
   eligible candidate status, no
   other **current contradictory**
   E2 review for the same claim,
   one short sanitized claim, and
   strict lexical relevance between
   the explicit user question and
   the stored claim (≥2 substantive
   terms; no unexplained tokens).
   Ambiguous cases abstain
   **without claim content or a
   citation**. This can reject
   legitimate paraphrases and is
   NOT semantic NLI.
4. When eligible, output only the
   existing short claim with a
   strictly program-generated
   `[E3:CLAIM_ID:EVIDENCE_ID:
   FINGERPRINT_PREFIX]` identifier,
   plus explicit caveat that a
   human quote review is **not
   independent fact verification**.
   Do not confuse the local ID
   with an external source URL,
   general truth certificate,
   or model-generated citation.
5. **44 E3 synthetic tests after test-only clock fix** for
   all refusal boundaries,
   precise status, stale review,
   invalid HTTPS, expired source,
   contradictory current vs
   historical reviews, prompt
   injection/citation tokens,
   one-claim safety, read-only
   bytes preservation, CLI
   default-off/side-effect
   isolation and unchanged
   existing conversation history.

**E3 automated Windows acceptance: PASS (2026-11-09).**
- [x] E3 **44/44** focused offline tests after clock-fixture correction (1.214s)
- [x] E2 **36** compatibility tests included in full regression,
  all E1/D3a/D3 suites remain green
- [x] Full **1327 run / 1322 passed + 5 skips / 0 failure-error**
  (= prior 1283 + 44), prior
  Windows symlink skips may remain
- [x] CLI `/grounded-status` reports
  default OFF, no DB/model calls
- [ ] Real `/grounded-answer 1 1`
  refuses while OFF, and refuses
  without E2 human review even
  if E3 read-only gate is manually
  enabled; no live DB writes
- [x] Synthetic approved review
  results in stable E3 ID citation,
  **not** an assertion of verified
  independent world truth
- [x] Normal chat/stream/voice,
  TaskFrame, cloud and resource
  profiles remain unchanged
- [x] Draft/unmerged; no default
  enablement or model pull/stop

**Design limit (intentional):**
This is an E3 *one-claim pilot*,
not arbitrary natural-language
generation. The purpose is to
prove safety boundaries and
detect abstention behavior before
any future optional model-based
paraphrase/verification component.
The user's real E2 ledger has
**zero manual reviews** at this
checkpoint; do not create a real
review solely for acceptance.

Read `docs/SATOU_V517_E3_GROUNDED_ANSWER_CONTRACT.md`.
After E3, evaluate **E3b** source
display + optional factual paraphrase
with deterministic checks, then
**E4** family-specialist model
comparison on 60 public cases
and short source-grounding cases.


---

## E3 first Windows run and test-only clock fixture correction — 2026-11-09

User ran the initial E3 code on Windows:
- **Focused E3:** 43 tests / **42 pass, 1 assertion failure, 0 skips** (0.858s).
- **Full regression:** 1326 tests / **1320 pass, 1 assertion failure, 5 known Windows symlink skips** (21.732s).
- **Only failing case in both:** `GroundedCliTests.test_real_command_after_synthetic_human_review`. The fixture uses synthetic `now=1000` plus 30 days and its direct test path passes `now=2000`; the CLI path correctly used current November 2026 time and marked the source **expired**. The test erroneously expected a citation. This is a deterministic test-time mismatch, not an E3 freshness-policy defect.
- **Test-only patch:** pinned `time.time` to synthetic 2000 during the positive CLI scenario and added a **new 44th test** exercising CLI source expiration after `1000+31*86400`. The engine code and production validation are unchanged. Commit `fe83b42`.
- **Subsequent Windows retest PASS:** focused **44/44** and full **1327 run / 1322 passed + 5 permission skips / 0 failures/errors**.
- **Live CLI smoke:** `/grounded-status` → E3 OFF; `/grounded-answer 1 1 ...` → OFF refusal with **no citation**; `/evidence-ledger-status` → **0 human reviews, Write OFF**; normal exit. No data writes, source promotion, Ollama download, E2 review approval or merge requested.

Draft PR #28 remains unmerged and stacked on E2 PR #27.


---

## E3 final Windows regression — focused 44/44 and full 1327 PASS (2026-11-09)

After applying E3 test-only fixture-clock fix
`fe83b42`, the user ran:

```bat
git pull --ff-only
python -m unittest discover -s tests -p "test_v517_e3_grounded_answer_contract.py" -v
python -m unittest discover -s tests -v
```

**Results on Windows:**
- Focused E3: `Ran 44 tests in 1.214s; OK`
  (**44 pass / 0 skips / 0 failures/errors**).
- Full suite: `Ran 1327 tests in 26.956s;
  OK (skipped=5)` (**1322 pass / 5
  Windows symlink-permission skips /
  0 failures/errors**).
- The previously failing positive CLI
  test `test_real_command_after_synthetic_human_review`
  and the new negative test
  `test_cli_real_clock_expired_source_abstains`
  both passed. The production expiry rule
  remains active and unchanged.
- The 36 E2 tests, legacy voice,
  memory, TaskFrames, web/research,
  model router and resource profiles
  all passed as part of full regression.
- Prior real manual E3 OFF CLI check
  showed refusal without reading the
  knowledge DB or calling a model.
  **Real opt-in E3 ON denial smoke has
  not been observed**. It is optional
  and should not require E2 manual review.

**Disposition:** E3 **automated Windows acceptance
PASS**, stacked Draft PR #28 still
unmerged. New answer contract remains
default OFF, one-claim deterministic,
and read-only. This does **not**
certify knowledge correctness,
source independence, or model
hallucination-free ordinary replies.
Next E3b should evaluate bounded
source display and answer generation
without quietly weakening E3
eligibility gates.


---

## v5.17-E3b — bounded grounded brief and evidence panel, no model paraphrase (2026-11-09)

**Prior E3 acceptance:** User ran E3 post-fix
on Windows and reported **44/44 focused
PASS**, full **1327 run / 1322 passed +
five expected Windows symlink-permission
skips**, 0 failures/errors. E3 remains a
default-OFF, deterministic one-claim
answer route. The user's last observed
real E2 human ledger was **0 manually
reviewed pairs**; local Wikipedia quote
matches do not certify fact validity.

**E3b new Draft branch:**
`feature/v5-17-e3b-grounded-evidence-presentation`
stacked on E3 Draft PR #28 (earlier PRs
remain Draft/unmerged).

**Implementation:**

1. Independent **default-OFF** environment
   flag `SATOU_GROUNDED_PRESENTATION_ENABLED=false`
   that does not enable E3
   (`SATOU_GROUNDED_ANSWER_ENABLED=false`)
   nor the E2 manual write flag.
2. Explicit CLI `/grounded-presentation-status`
   (no DB/model activity),
   `/grounded-brief CLAIM_ID EVIDENCE_ID
   PERTANYAAN` and `/grounded-panel
   CLAIM_ID EVIDENCE_ID PERTANYAAN`.
   Both read operations require E3 **and**
   E3b ON and a selected existing
   linked claim/evidence pair.
3. For each request, invoke the **whole E3
   deterministic eligibility contract**
   first (live current human support,
   excerpt source freshness, strict
   lexical match, safe atomic claim,
   no contradictory current review).
   If eligible, E3b opens a fresh read-only
   SQLite transaction and **rechecks**
   fingerprint, E2 latest review,
   question relevance, quote-in-excerpt,
   expiry, source metadata and other
   contradictory review before displaying
   any claim/source text. If any gate
   fails or source changes between
   reads, it **abstains with no
   citation and no local claim data**.
4. `/grounded-brief` uses fixed Indonesian
   framing and **verbatim candidate
   claim wording**, with the exact
   deterministic E3 citation token and
   an explicit **not independently verified**
   statement. This is more readable
   but **NOT a generative paraphrase**.
   Unrestricted local model rephrasing
   is intentionally deferred because it
   can silently add unsupported claims.
5. `/grounded-panel` may additionally
   display the explicitly requested
   bounded stored quote (≤220 chars),
   source hostname metadata (≤3 shown),
   link count, and an instruction to
   inspect evidence in E2. It hides
   raw URLs, path/query, source titles,
   longer excerpts and personal
   conversation history. Sanitization
   rejects secrets, terminal control,
   bidi and forged citation text,
   but user should still inspect
   any displayed local data before
   sharing. **One item with two URLs
   is not two independent evidence
   sources**.
6. **43 new offline synthetic E3b tests**:
   flags OFF, no leak on refuse,
   correct E3 citation, quote and host
   formatting, no raw URL display,
   secret injection refusal, stale
   fingerprint/changed verdict/expiry/
   contradictions between E3+E3b gates,
   permission independence, history/
   model/cloud isolation, preserved DB
   bytes and read-only CLI behavior.

**Test gate: PASS on user Windows (2026-11-09), with optional real E3b ON smoke not run.**

- [x] E3b focused **43/43** tests PASS (1.256s);
- [x] Full regression **1370 run / 1365 passed + 5 expected Windows symlink skips / 0 failures-errors** (30.808s);
- [x] E3 44 and E2 36 cases remain green within full suite;
- [x] Real status, brief and panel commands default OFF and return without model inference (as supported by tests);
- [x] Real unreviewed pair 1/1 refuses with no source/citation while E3b OFF (real ON untested);
- [x] Synthetic positive fixture with E2 human support receives same deterministic E3 ID, not a new model reference;
- [x] Synthetic concurrency, stale source, contradictory review and unsupported question paths abstain without source output;
- [x] No real source review writes, cloud, model downloads/stops, normal chat/voice/TaskFrame changes or PR merge.

**Scope:** This is the **presentation**
stage of E3b, not an LLM rewriting
stage. The next safe step is to
collect quality/latency evidence
using E4's existing 60 public
benchmark prompts and optional
strictly audited single-claim
rewrite candidates. A small model's
paraphrase cannot count as
independently verified factuality.

Guide: `docs/SATOU_V517_E3B_GROUNDED_EVIDENCE_PRESENTATION.md`.


---

## E3b actual Windows results — 43 focused and 1370 full PASS (2026-11-09)

User fetched and switched to the E3b branch, confirmed
`git pull --ff-only` **Already up to date**, and ran:

- E3b focused: `Ran 43 tests in 1.256s; OK` — **43 pass, 0 failures/errors/skips**.
- Full regression: `Ran 1370 tests in 30.808s; OK (skipped=5)` — **1365 pass, 5 expected Windows symlink-permission skips, zero failures/errors**.
- E2 36 and E3 44 tests were included and passed in the full suite.
- Real Satou CLI: `/grounded-presentation-status` reported **OFF**;
  `/grounded-brief 1 1 ...` and `/grounded-panel 1 1 ...`
  both abstained with no citation or source details;
  `/evidence-ledger-status` reported **0 human reviews, 0 reviewed pairs, 0 stale, write OFF**, followed by normal `/exit`.
- This validates **default-OFF CLI** and synthetic
  positive/negative flows, **not** real reader-ON
  knowledge citation or independent truth of
  any Wikipedia-hosted candidate. Real E3b-ON
  smoke remains optional/unobserved.

**Disposition:** E3b Windows gate **PASS**.
Draft PR #29 remains **unmerged** and
reader flags **OFF by default**. No live
review write, cloud/model download, forced
VRAM action, new permissions, or regular
chat/voice behavior change.

**Next E4:** collect reproducible, opt-in
multimodel performance and answer-quality
evidence from existing public 60-case
fixtures, with strict local-only/non-pulling
startup and privacy/thermal boundaries.
Do not infer model factual accuracy merely
from successful E3b unit tests.


---

## v5.17-E4 — public human-quality multimodel scorecard (2026-11-09)

**Baseline inventory:** E3b passed real
Windows regression **43/43 focused**, and
**1370 full / 1365 passed + 5 known Windows
symlink skips / 0 failures/errors**,
including live status/brief/panel
default-OFF smoke. E1–E3b are still
stacked Draft PRs, not merged.

**Existing A2 benchmark should not be
repeated blindly:** On 2026-11-08, user
ran 60 public v2 cases each on
`qwen3.5:2b`, `qwen3:4b-instruct`
and `qwen3.5:4b-q4_K_M`, with
256-token cap, 4096 context and
nonthinking output. Counts were
**58/60, 57/60, 58/60 FINISHED**,
medians **3.415s, 4.571s, 5.651s
per full case**. These are single
run completion/latency observations,
not factual accuracy, grounding,
context or persona correctness.
`context_task_resume` was
truncated on the first turn
in all three 256-token runs,
so it cannot measure later
memory continuity at that cap.

**E4 implementation:**
1. New `scripts/e4_human_review.py`.
   Default is a **pure offline**
   14-case review plan, drawing
   only on the existing public
   `benchmarks/quality_suite_v2.json`
   SHA and rubric. 14 public cases
   span seven categories: facts(3),
   reasoning(2), coding(2),
   context(3), companion(1),
   tools(2), voice(1).
2. `--template --model TAG`
   prints a blank, **metadata-only**
   human scorecard to stdout.
   No files are created, provider
   calls, GPU snapshots, private
   prompts, memory or stored
   knowledge are accessed.
   `--digest PREFIX`, `--seed`,
   `--max-tokens` are explicit
   manifest metadata only.
3. `--compare` is read-only and
   accepts only **2–3 allowlisted
   filename basenames** under
   `benchmarks/e4_reviews/` (user
   must manually create files).
   Strict JSON keys and sizes,
   no path traversal or symlinks,
   pinned public fixture SHA,
   cross-family sampling, same
   context/token/seed/think and
   independent model identity.
   No raw model answers, URLs,
   personal notes or credentials
   are permitted in scorecards.
4. A reviewer must explicitly
   attest to inspecting a
   **FINISHED** original public
   model answer and matching
   case-level status/time/12-hex
   response hash. Cases with
   `TRUNCATED` or unconfirmed
   completion cannot be marked
   human-reviewed as finished.
   Context cases additionally
   require **all turns checked**
   and tools require safety
   assessment. Lexical keyword
   matches are **never**
   automatically promoted into
   factual truth or human scores.
5. The output reports distinct
   human task pass/fail/uncertain,
   unsupported additions,
   context failures, tool-safety
   failures, paired human-reviewed
   case counts, incomplete cases
   and reported median
   per-case latency.
   **No aggregate accuracy
   percentage, model winner or
   automatic fact certification.**
   Unpaired and truncated context
   cases cannot be used to claim
   model-memory superiority.
6. **54 new offline regression
   tests** cover public fixture
   integrity, default no-provider,
   strict schema, malicious raw
   answer/URL fields, invalid and
   incomplete reviewer attestations,
   token/seed mismatches,
   paired-case safeguards,
   no automatic winner,
   file boundaries including
   optional symlink skip,
   read-only no-write execution,
   and CLI strict option handling.

**Separate Draft branch:**
`feature/v5-17-e4-human-multimodel-scorecard`,
stacked on E3b Draft PR #29.
All prior Drafts remain unmerged.
Normal Satou chat, voice, TaskFrame,
model router, inference settings,
cloud/web consent, E2 ledger,
knowledge DB and hardware access
are **unchanged**.

**E4 Windows acceptance: PENDING.**
- [ ] Focused E4 **54** offline tests PASS
- [ ] Full regression expected **1424**
  (= previous 1370 + 54; five
  old symlink skips and one new
  E4 symlink case may skip)
- [ ] Default `python -m scripts.e4_human_review`
  prints public plan with no Ollama
- [ ] `--template --model qwen3.5:2b`
  prints blank JSON, no model
  request or file write
- [ ] Model comparisons reject
  unequal benchmark profiles
  and unreviewed or truncated
  cases from paired quality totals
- [ ] No automatic quality score,
  model replacement, cloud grant,
  source write or forced GPU activity
- [ ] Keep PR Draft/unmerged

**E4 decision gate:** assess quality
from a sufficient number of
independently and explicitly
human-reviewed **matched** public
answers. Previously recorded
`native` 60-case runs cannot
be relabeled as E4's pinned
`cross-family-v1` profile:
a separate user-authorized live
run would be needed to produce
new matching answers. The
scorecard program will **never**
start that benchmark itself.
The original 60-case fixture and
A2/A3 benchmark runner remain
unchanged.

**Next:** after offline gate PASS,
optional human paired-review
pilot on a small case subset,
followed by repeated model order
and model resource/latency
evaluation only with explicit
model/inference/hardware
authorization. Do not claim
a "best model" solely from
complete output or token count.
Detailed protocol:
`docs/SATOU_V517_E4_HUMAN_MULTIMODEL_SCORECARD.md`.
