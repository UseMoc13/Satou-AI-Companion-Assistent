# Satou v5.17-D3 — Explicit Resource Profiles

**Implementation:** `feature/v5-17-d3-resource-profiles`,
stacked on D2 Draft PR #23. **D3 Windows tests not yet run.**
No default, GPU, cloud or existing process is changed automatically.

## Why this stage exists

D2 user-run Windows evidence:

- D2 26/26 focused tests; full regression 1141 with 1137
  passed and four Windows symlink skips; zero failures/errors.
- A local `!fast` chat with `keep_alive=0` was followed
  by disappearance of qwen3.5:0.8b from `ollama ps`.
- With `chat=30s`, Qwen3.5:2b and embeddinggemma were
  absent after a completed 40-second idle period.
- On **chat=120s**, two short consecutive Qwen3.5:2b
  requests showed an Ollama load-stage improvement from
  **8.72s cold-ish to 0.57s warm**, and stage sums
  **11.01s → 3.45s**, but with different output
  counts and no end-to-end voice measurement.
- The 4GB GPU's NVIDIA allocation reached 3827 MiB
  during mixed model activity. The hybrid knowledge
  configuration is enabled in user environment:
  `knowledge=True`, `context=True`,
  `semantic=True`, `retrieval=hybrid`,
  `embed_model=embeddinggemma`.
- The local `/api/embed` provider previously kept
  the embedding model loaded for `30s`, separately
  from the direct chat policy. Model quality and
  factual precision remain separate concerns.

These facts justify **configurable trade-offs**, not
a new universal default or automatic GPU watchdog.

## Preset lifetime profiles

**Profiles are global per Satou process**, not per
TaskFrame. Model residency occupies common physical
RAM/VRAM even when conversation histories stay isolated.

| Profile | Chat role | Fast role | Automatic hybrid query embedding | Goal |
| --- | --- | --- | --- | --- |
| **Interactive** | `120s` | `0` | `30s` | Favor a fast second dialogue turn |
| **Low Memory** | `30s` | `0` | `0` | Reduce post-request residency |
| **Off** (default) | Existing D2 if opted in, else legacy | Existing D2 if opted in, else legacy | Provider's previous `30s` | Preserve compatibility |

Interpretation:

- `0` asks the Ollama server to unload a model
  **after finishing that request**, not before.
- `120s` retains the chat model for up to two
  minutes of inactivity in that client/server
  session; another client can renew it.
- `low-memory` embedding `0` is only a
  **candidate**; repeated semantic retrieval
  may become slow due to embedding reloads.
  Do not claim it was live benchmarked.
- An already loaded model may retain its old
  expiration until its next request or someone
  else's session expires. Changing profile does
  **not** make a second `ollama stop` request.
- There is **no automatic model-selection change**:
  `!fast` and `!local` still select explicitly,
  and D1's separate default-OFF sticky router
  continues to own model role selection.
- There is **no cloud escalation**, file or PC
  tool permission change, or context mixing.

### Which embedding requests are affected?

Only `Assistant._knowledge_context` builds
`KnowledgeEmbeddingLifetimeAdapter` for the
**automatic local hybrid knowledge query** if
a profile is active. That adapter calls the
existing `Ollama.embed(model, text, keep_alive=...)`
method. When a profile is OFF the **original
Ollama client** is passed without adapter, and
`Ollama.embed` retains its `30s` default.

Other paths intentionally remain untouched:

- manual `/knowledge-index` / batch embeddings;
- research extraction and evidence reviewing;
- companion memory's lexical retrieval;
- voice warmup and model preloading;
- independent local Ollama clients and
  other applications, cloud APIs, models
  installed and server process configuration.

Therefore D3 is **not a complete GPU resource
scheduler**, and `/residency-status` still
provides only read-only snapshots from
`/api/ps` and optional NVIDIA telemetry.

## Runtime controls (text CLI only)

| Command | Meaning |
| --- | --- |
| `/resource-profiles` | Show static preset descriptions, no provider/API calls |
| `/resource-profile` / `/resource-profile status` | Effective profile, no provider/API calls |
| `/resource-profile interactive` | Opt in to RAM-only Interactive, takes effect on future calls |
| `/resource-profile low-memory` | Opt in to RAM-only Low Memory, takes effect on future calls |
| `/resource-profile off` | Return to pre-existing D2 opt-in or legacy behavior |
| `/residency-policy` | Show *effective* D3 profile if selected; otherwise D2 or legacy |
| `/residency-status` | Explicit **read-only** local Ollama /api/ps plus NVIDIA snapshot |

Optional startup override (default `off`):
`SATOU_RESOURCE_PROFILE=interactive` or
`SATOU_RESOURCE_PROFILE=low-memory` for one
shell session. An invalid profile is rejected
rather than silently interpreted as a
permissive default.

**Priority:** D3 active profile > D2
`SATOU_MODEL_LIFETIME_ENABLED=true`
for **direct chat/stream** only > existing
`SATOU_OLLAMA_KEEP_ALIVE` setting. The
automatic hybrid knowledge embedding follows
the D3 selected profile; when D3 is OFF, the
embedding provider's original `30s` remains.

The active profile is not saved to SQLite,
not written to `.env`, and not persisted
after restart. It does not create a new
assistant identity, TaskFrame, conversation
history or memory store.

## Acceptance: Windows offline first

In **CMD** (not PowerShell):

```bat
git fetch origin
git switch --track origin/feature/v5-17-d3-resource-profiles
git pull --ff-only

REM NEW offline D3 tests; no model or GPU calls
python -m unittest discover -s tests -p "test_v517_d3_resource_profiles.py" -v

REM Stacked baseline regressions
python -m unittest discover -s tests -p "test_v517_d2_residency.py" -v
python -m unittest discover -s tests -p "test_v517_d_model_policy.py" -v
python -m unittest discover -s tests -p "test_v517_c_task_context.py" -v
python -m unittest discover -s tests -p "test_v517_b_reliability_thermal.py" -v
python -m unittest discover -s tests -v
```

D3 contains **35 newly written offline tests**.
The previous full D2 suite had **1141 total**
(1137 pass and four Windows skips). Expected
full suite count is **1176**, provided no other
test inventory changes. **Neither 35 nor 1176
has been run on the user's Windows laptop yet.**
Counts are *expectations*, not pass claims.

### Short CLI smoke — after offline tests pass

No environment flags needed for manual profile
selection; Satou starts with the profile OFF.

```bat
python main.py
```

In Satou text CLI:

```text
/resource-profiles
/resource-profile status
/residency-policy
/resource-profile interactive
/resource-profile status
/residency-policy
!local Jelaskan primary key dalam satu kalimat.
!local Jelaskan foreign key dalam satu kalimat.
/residency-status
/resource-profile low-memory
/residency-policy
!fast Beri satu kalimat semangat.
/residency-status
/resource-profile off
/residency-policy
/exit
```

After two `!local` prompts with Interactive,
the second chat model load should *tend* to
be much faster **if it remains loaded**. It
is not guaranteed if another Ollama process
changes memory availability or evicts it.

For optional **embedding lifetime** smoke,
compare status and Ollama model residency before
and after a single local knowledge query when
the already-enabled hybrid retrieval store has
indexed records. A profile selection alone
**does not** load the embedding model.
Low Memory's `embed=0` may unload embeddings
after query, increasing future semantic
lookup latency; test a few requests only
and observe the quality tradeoff.

A separate CMD terminal can read:

```bat
ollama ps
nvidia-smi --query-gpu=temperature.gpu,memory.used,power.draw --format=csv
```

Do not run a long thermal benchmark or issue
`ollama stop` to force expected results.
No GPU state, cloud access, data or file action
is changed by status or profile selection.

### Optional CMD environment profile

```bat
set "SATOU_RESOURCE_PROFILE=interactive"
python main.py
set "SATOU_RESOURCE_PROFILE="
```

If using PowerShell instead use
`$env:SATOU_RESOURCE_PROFILE = "interactive"`,
then `Remove-Item Env:SATOU_RESOURCE_PROFILE -ErrorAction SilentlyContinue`.
Avoid mixing syntaxes across terminals.

## Pending acceptance gates

- [x] New D3 **35/35** focused offline tests PASS on user Windows
- [x] Stacked D2/D1/C2/B pass in full Windows regression: **1176 run, 1172 pass + 4 expected Windows symlink skips**, 0 errors/failures
- [x] Read-only CLI paths and selection pass mocked no-provider tests; live commands work without unexpected inference
- [x] Mocked direct text/stream TTL tests PASS; real interactive chat warm reuse observed
- [x] Mocked automatic hybrid-query adapter honors selected TTL (legacy 30s vs low-memory 0); actual low-memory embed unload NOT verified
- [x] Default-OFF preserves provider and D2 behavior in tests and live CLI status
- [x] TaskFrame/history and cloud permission boundaries pass offline unit tests; real TaskFrame switch not included in this smoke
- [ ] Low-memory **query embedding=0** live sample is still missing; Interactive warm chat reuse PASS
- [x] NVIDIA snapshots captured, but variation is not assigned causally to mode or specific model
- [x] No stop/pull/background monitor/thermal-default changes in D3 code or observed CLI; Draft PR unmerged

**Keep PR Draft, default OFF, stacked on D2 #23.**
D3 validates explicit resource decisions and
existing-provider compatibility. Automatic
multi-model scheduling would require a separate,
well-scoped future milestone and user approval.


## Windows acceptance checkpoint — November 9, 2026

**User-run evidence:** On the D3 branch, `git fetch`,
`git switch --track`, and `git pull --ff-only`
completed successfully. Exact focused and full-suite results:

| Run | Tests | Result |
| --- | ---: | --- |
| `test_v517_d3_resource_profiles.py` | **35** | **35 OK**, 0 failures; 0.045 s |
| `python -m unittest discover -s tests -v` | **1176** | **1172 passed**, **4 Windows symlink-permission skips**, 0 failures/errors; 27.582 s |

An argparse usage message for intentionally invalid thermal
`--samples/--interval` arguments is emitted by a **negative
validation test** that ends `ok`; it is not an unexpected
test-suite error.

### Actual manual text-CLI smoke

1. `/resource-profiles` listed the static policies.
   `/resource-profile status` initially said
   **OFF**, fallback **SATOU_OLLAMA_KEEP_ALIVE**
   (legacy).
2. `/resource-profile interactive` switched
   successfully in RAM. `/residency-policy` showed
   **fast=0, chat=120s, automatic knowledge embed=30s**.
   Two consecutive **qwen3.5:2b** `!local` requests:

   | Ollama profile | First (primary key) | Second (foreign key) |
   | --- | ---: | ---: |
   | Model load | **6.43 s** | **0.27 s** |
   | Prompt | 0.40 s | 0.13 s |
   | Generation | 1.19 s | 1.94 s |
   | 3-stage sum | **8.02 s** | **2.34 s** |
   | Output | 45 tokens | 73 tokens |

   The **6.16 s / 95.8% lower model-loading stage**
   and **5.68 s / 70.8% lower profile-stage sum**
   on the second request are evidence of real warm
   reuse *for this one two-turn session*, NOT a
   statistically averaged performance result or
   full voice STT/LLM/TTS timing.

3. `/residency-status` during Interactive reported:
   **qwen3.5:2b** (`size_vram=1768 MiB`) and
   **embeddinggemma:latest** (`649 MiB`), total
   **2417 MiB Ollama-reported model VRAM**.
   Independently, NVIDIA reported **3284 MiB**
   all-process GPU allocation, **64°C**, **37.0W**.
   These accounting scopes/times differ.
4. `/resource-profile low-memory` changed
   policy to **fast=0, chat=30s, automatic knowledge
   embed=0**, then a single `!fast` request used
   qwen3.5:0.8b (`load=3.66s, prompt=0.24s,
   generate=0.19s, 14 tokens`).
   Subsequent `/residency-status` listed **only
   qwen3.5:2b** (`size_vram=1768 MiB`),
   NVIDIA **2238 MiB**, **54°C**, **13.1W**.
   Fast 0.8b no longer loaded, consistent with
   `fast=0`. The embedding model also did
   not appear, **but this does NOT confirm
   `knowledge embed=0`**: no isolated new
   Low Memory **hybrid knowledge retrieval**
   request or /api/embed request trace appears
   in this log. The previously loaded embedding
   model may have expired naturally under
   the earlier **30s** policy.
5. `/resource-profile off` returned to
   **OFF/legacy direct keep_alive** as expected;
   Satou exited normally.

The NVIDIA allocation changed from **3284 MiB**
at the Interactive snapshot to **2238 MiB**
later (difference **1046 MiB**). Because model
requests, elapsed time, and loaded-model lists
changed, the complete difference must **NOT**
be credited to Low Memory selection.
No post-expiry independent NVIDIA measurement
or exact cause of each allocation was established.

### Quality issue unrelated to profile selection

The model's answer to **Foreign Key** said the
referencing column contains **unique values**,
which is **incorrect in general**: foreign
key values can repeat and may be nullable.
It also added an irrelevant "address" example.
The question requested a short explanation,
so this is a **factuality/conciseness defect** in
the local model/knowledge prompt path, not a
failure of the D3 lifetime controller.
Retain this observation for the separate
A3 quality/model evaluation; do not mark
model-answer quality as a D3 PASS.

### Remaining minimal confirmation

**Offline logic, regression, manual profile
selection, direct chat/fast TTL and Interactive
warm reuse: PASS in the observed Windows run.**
The **Low Memory automatic embedding TTL=0**
feature is **unit-tested but not demonstrated**
by a live isolated semantic knowledge request.
A follow-up can select Low Memory, run one
normal local query for known indexed knowledge,
then immediately read `/residency-status`
and `ollama ps`. Even then, a missing
embedding model is circumstantial unless
the active query really used the semantic path.
No model stop/pull, cloud permission, or
long thermal benchmark is needed.

**Disposition:** D3 targeted acceptance
**PASS for tests and interactive CLI scope**;
live embedding lifetime effect remains
**PENDING**. Keep `SATOU_RESOURCE_PROFILE=off`
as default, D3 Draft PR #24 unmerged.


---

## Additional low-memory indexed-knowledge smoke — November 9, 2026

**New user-supplied live CMD evidence** (Satou text CLI, after D3
35/35 focused and 1176 full regression PASS; no D3 code modifications):

1. `/resource-profile low-memory` successfully selected the session
   profile. `/residency-policy` printed
   **direct fast=0, chat=30s, automatic knowledge embed=0**.
2. `/knowledge-stats` printed **14 unique notes, 14 sources,
   14 fresh / 0 requiring recheck, 14 embeddings indexed / 0 pending**.
   Prior Windows settings inspection on the same project reported
   **knowledge=True, context=True, semantic=True, retrieval=hybrid,
   embed_model=embeddinggemma**. The checked-in code
   `knowledge_manager._retrieve` calls
   `SemanticKnowledgeIndex.hybrid_search` when those gates are active
   and an index exists, which calls
   `semantic_search -> embedder.embed(...)`; the D3 adapter uses
   the selected `keep_alive="0"` for **automatic knowledge queries**.
3. A single generic `!local` question ("Jelaskan salah satu topik
   yang sudah tersimpan dalam knowledge Satou") returned
   a **Hollow Knight** summary through `qwen3.5:2b`;
   the model reported **load=7.96s**, **prompt=0.44s**,
   **generate=2.98s**, **95 output tokens**.
   Total three reported stages **11.38s**, not end-to-end voice time.
4. Immediately afterward `/residency-status` showed **one loaded
   model**: `qwen3.5:2b` (`size_vram=1768 MiB`,
   total `size=2816 MiB`). `embeddinggemma` was **not listed**.
   NVIDIA separately reported **2558 MiB** all-process allocation,
   **57°C**, **23.8W**.
5. `/resource-profile off` returned the session to OFF and
   Satou exited normally.

**Evidence interpretation:** This is **stronger circumstantial
support for low-memory embedding unloading** than the earlier
`!fast`-only smoke: the indexed local knowledge was nonempty,
hybrid retrieval was configured, the response mentioned a stored
knowledge topic, and embeddinggemma was absent after a local
request under `knowledge embed=0`. However, these logs show
**neither an individual `/api/embed` request with `keep_alive=0`
nor an application-provided successful semantic lookup trace**.
A silent lexical fallback, other Ollama clients, or a prior model
expiry cannot be ruled out from this output. Mark the observed
**single-resident-model outcome as PASS**, but the precise
**embed=0 request-level runtime proof remains PENDING**.

**Model semantic quality:** The reply claimed the information
came from online sites **"secara langsung"**. This test did
not establish any live external web request: the knowledge
store explicitly describes itself as **locally saved web
evidence not independently verified**. The correct distinction
is *saved local material originally obtained from web sources*,
not fresh web access. Also, the user requested one stored
knowledge topic but did not name Hollow Knight; grounding
of the chosen example in an actual retrieved excerpt is
not visible from this answer alone. This should be handled
under the separate model instruction-following and
grounding evaluation, not by changing TTL.

**D3 functional evaluation:** 35/35 focused, full
1176 tests, Interactive warm reuse, profile switching
and low-memory **observed residency** are green on
the user's Windows environment. No new default is
promoted: profile OFF, Draft PR #24 unmerged.
Before claiming definitive embedding `keep_alive=0`
effectiveness, use a *privacy-preserving request-level*
diagnostic (count and TTL only, no user query text),
or equivalent explicit local trace that does not
reissue a model request, stop models, or contact
external servers.
