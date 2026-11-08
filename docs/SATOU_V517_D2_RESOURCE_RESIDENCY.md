# Satou v5.17-D2 — Model Residency & Bounded Keep-Alive

**Status:** new D2 Draft branch, based on the **Windows-tested** D1
branch. **The NEW D2 code has not yet been tested by the user.**
Feature defaults remain **OFF**, and no model is pulled/stopped
by the changes.

## The concrete reason for D2 (user's D1 Windows report)

**D1 passed its Windows acceptance tests** on 2026-11-08:
- 34/34 D1 focused tests;
- 35/35 C2 TaskFrame tests;
- 26/26 B thermal tests;
- full test suite **1115 tests, 1111 pass + 4 expected Windows
  symlink skips**, 0 failures/errors, 36.829 seconds.

The user's real CMD two-topic smoke succeeded on control flow:
- `/model-registry` listed configured 0.8b fast / 2b chat,
  with clear unverified quality labels.
- `/model-preview` predicted fast for an exact low-stakes
  pantun and chat for a more complex inventory request.
- Task #1 (CRM) retained manual **chat** pin and its own Task Brief.
- Task #2 (Gaming / Hollow Knight) retained manual **fast** pin,
  used qwen3.5:0.8b, and returned the correct discussed game.
- Returning to CRM restored its **chat** pin, selected qwen3.5:2b
  and preserved the CRM Task Brief. Status reported two CRM
  turns and one Gaming turn.

**Remaining semantic quality failure:** The question
"Jelaskan dua modul CRM yang menjadi fokus kita" was
answered mostly as "Inventory", without naming
**Inventory** and **Stock Movements** distinctly.
The 2b model also introduced unrelated orders and
financial reporting as if relevant. This is a model
instruction-following and context-use gap, **not**
evidence of broken task routing. Record for A3/D
quality evaluation rather than treating it as fixed.

The separate 2-second NVIDIA temperature sample shows:
- GPU temperature **46–68°C**, maximum observed **68°C**;
- GPU total memory observed **3094 MiB** before chat,
  peak **3827 MiB** (~93.4% of a nominal 4096 MiB),
  and back near **3094 MiB** afterward;
- observed peak power **88.08 W**.

**Critical interpretation:** thermal samples from short
chats look cooler than a previous **85–86°C long
benchmark**, but do NOT establish sustained-workload
or 24/7 thermal safety. The 3827 MiB GPU allocation
leaves little headroom relative to nominal 4 GiB.
The 3094 MiB idle allocation does NOT prove how
many Ollama models were resident: nvidia-smi records
device allocations from all processes; Ollama's
`/api/ps` is needed for actual Ollama model inventory.

## What D2 actually implements

### 1. Manual, local, read-only residency diagnostics

`/residency-status` explicitly queries **only**
the configured local Ollama server's **GET /api/ps**
and reads the existing NVIDIA sensor snapshot.
The endpoint URL is strictly limited to
`http://127.0.0.1:PORT` or `http://localhost:PORT`
(with no credentials, query, path, URL redirects or
remote origin). The HTTP call has a **2-second**
timeout, reads at most 32 KiB, and validates up to
16 model entries. Model names and memory fields
are strictly checked; malformed responses are
rejected, not shown raw.

The command reports:
- *currently loaded* Ollama model names;
- Ollama-reported `size_vram` and `size` converted
  to MiB, plus an aggregate `size_vram`;
- **separately**, an NVIDIA temperature, all-process
  allocated GPU memory, and instantaneous power,
  where the sensor is available;
- a caution if device allocation exceeds
  3600 MiB (practical diagnostic, NOT a
  manufacturer damage or thermal limit).

The Ollama aggregate is **not equal** to NVIDIA
device allocated memory. These values come from
different scopes and timings. The diagnostic
does not stop, unload, install, pull, prewarm,
or run any model, and does not save snapshots.

`/residency-policy` shows whether the optional
per-request lifetime policy is active. It requires
no Ollama or GPU call.

**Official Ollama API:** `https://docs.ollama.com/api/ps`
documents GET `/api/ps` with model names and
`size_vram`. `https://docs.ollama.com/api/chat`
documents `keep_alive`, including `0`
to request immediate unload after a generation.

### 2. Optional strictly bounded per-request lifetime

Default `SATOU_MODEL_LIFETIME_ENABLED=false`:
**EXACT existing behavior** on direct chat and voice:
requests keep using `SATOU_OLLAMA_KEEP_ALIVE`
(default 30 minutes).

When **explicitly** enabled, only the existing
direct `Assistant.reply` and `reply_stream`
Ollama `/api/chat` calls use different
`keep_alive` values based on role:

| Local role | D2 opt-in default | Interpretation |
| --- | --- | --- |
| fast | `0` | Ask Ollama to unload that model after completing the request |
| chat | `30s` | Retain chat model briefly for interactive follow-ups |

Allowed override values are **only**
`0`, `15s`, `30s`, `60s`, `120s`,
and `300s`. Invalid or unbounded values
are refused before the model is called.
A zero lifetime can make later interactions
slower because the model must be reloaded.

No additional API call, `ollama stop`,
`ollama pull`, file write or background
resource manager is introduced by enabling
this policy. This modifies only a field in
the existing local chat HTTP request, and
only if the flag is ON.

**NOT covered:** manual research extraction,
embeddings, web-answer summaries, smart
web classifier, voice warmup/preloads
and other independent Ollama clients.
They preserve their existing `keep_alive`
choices, so old model allocations can remain.
Even 0 on both fast/chat would not guarantee
the GPU is exclusive or unloaded from other
processes. D2 is a **bounded lifetime policy**,
not a universal GPU scheduler.

B's opt-in Thermal Guard still independently
performs its existing admission and stream checks
when enabled. Neither D1 nor D2 changes
power limits, fans or GPU clocks. A user
should not assume 4 GiB VRAM always suffices
for multiple simultaneous larger models.

## Commands

| Command | Network/side effects |
| --- | --- |
| `/residency-policy` | Reads in-RAM settings only, no inference |
| `/residency-status` | **GET localhost /api/ps** + **read-only nvidia-smi**; no model load/stop |
| `/model-registry` | Existing configured role list; no HTTP |
| `/model-status` | Existing in-RAM per-task routing policy; no HTTP |
| `/model-preview TEXT` | Existing deterministic role decision; no inference |

**No new command permits a model action, downloads models,
or grants cloud/web/file access.**

## Windows test and smoke plan

Use **CMD**, not PowerShell, for the `set` syntax:

```bat
git fetch origin
git switch --track origin/feature/v5-17-d2-resource-residency
git pull --ff-only

REM NEW D2 offline tests, no network/GPU
python -m unittest discover -s tests -p "test_v517_d2_residency.py" -v

REM Compatibility
python -m unittest discover -s tests -p "test_v517_d_model_policy.py" -v
python -m unittest discover -s tests -p "test_v517_c_task_context.py" -v
python -m unittest discover -s tests -p "test_v517_b_reliability_thermal.py" -v
python -m unittest discover -s tests -v
```

D1's previous full suite was **1115 tests, 4 skips**.
D2 adds **26** new offline tests, so **1141 total**
is an **expected** count, NOT a validation result.

### First: read-only smoke, with lifetime flag OFF

```bat
python main.py
```

Inside Satou:

```text
/residency-policy
/residency-status
/model-registry
/exit
```

This does not run LLM inference. If
`/residency-status` says unavailable,
inspect `ollama ps` manually; do not
silently assume zero loaded models.

### Second: short opt-in lifetime behavior (ONLY after tests)

```bat
set SATOU_STICKY_ROUTER_ENABLED=true
set SATOU_TASK_CONTEXT_ENABLED=true
set SATOU_MODEL_LIFETIME_ENABLED=true
python main.py
```

Inside Satou:

```text
/residency-policy
/residency-status
/model-status
/task-start CRM
/task-brief CRM Laravel; dua modul fokus: Inventory dan Stock Movements.
!local Sebutkan dua nama modul fokus tanpa menambah modul lain.
/residency-status
/task-start Gaming
/task-brief Kita membahas Hollow Knight.
/model-pin fast
Apa game yang sedang kita bahas?
/residency-status
/task-switch 1
/model-status
!local Sebutkan kembali dua modul yang kita bahas.
/residency-status
/exit
```

For an independent baseline, use a second CMD:

```bat
ollama ps
nvidia-smi --query-gpu=temperature.gpu,memory.used,power.draw --format=csv -l 2
```

The original user-observed 3094 MiB baseline may
include models loaded by earlier commands or
other GPU processes. **D2 does not retroactively
unload them**. Compare `ollama ps`,
`/residency-status`, and the separate
NVIDIA reading before/after short requests
to diagnose which model remained resident.

After exiting, **clear the temporary CMD flags**:

```bat
set SATOU_MODEL_LIFETIME_ENABLED=
set SATOU_STICKY_ROUTER_ENABLED=
set SATOU_TASK_CONTEXT_ENABLED=
```

If using PowerShell instead:
`$env:SATOU_MODEL_LIFETIME_ENABLED = "true"`;
clear via `Remove-Item Env:SATOU_MODEL_LIFETIME_ENABLED`.
Do not mix CMD and PowerShell environment syntax.

### Pending acceptance gates

- [x] D2's 26 new offline tests passed on Windows
- [x] Full regression: 1141 tests / 1137 passed + 4 expected Windows symlink skips, zero failures (24.317 s)
- [x] `/residency-status` lists two locally loaded models; manual `ollama ps` confirms same model names (not byte-for-byte comparable)
- [x] Read-only status/policy run without inference in live CLI smoke; offline tests cover lack of provider calls
- [ ] Explicit opt-in TTL values reach direct chat/stream API
- [x] Default OFF is visible in live `/residency-policy`, with no TTL control exercised; offline regression confirms legacy `keep_alive` unchanged
- [ ] Real model switch smoke shows appropriate running-model/VRAM observations
- [ ] No unapproved Ollama stop/pull, new cloud request or GPU power/fan changes
- [ ] No claim of sustained safety or universal model correctness

**Keep Draft / unmerged until Windows evidence arrives.**
The results should determine whether we need a D3
**manual, consent-gated unload workflow** or just
adjusting per-request lifetime; do not add
automatic global unloading without explicit
approval and tests.


## Windows D2 verification checkpoint — November 8, 2026

**ACTUAL USER RESULTS, not expected test counts:**

- D2 new offline tests: **26 run / 26 OK**, 0 failures;
- Full regression on the D2 branch: **1141 run, 1137 passed,
  4 Windows symlink-permission skips, 0 failures or errors**, 24.317s;
- Default-off CLI smoke: `/residency-policy` printed
  **"Model lifetime: OFF (default)"**, and `/residency-status`
  completed locally with two loaded models and separate NVIDIA telemetry;
- `/model-registry` still reported configured role names, not
  a claim that it checked installed models.

**Read-only Ollama /api/ps report:**

| Loaded model | Ollama `size_vram` | Ollama total `size` |
| --- | ---: | ---: |
| `qwen3.5:2b` | **1768 MiB** | **2816 MiB** |
| `qwen3.5:0.8b` | **534 MiB** | **534 MiB** |
| **Sum of reported model VRAM** | **2302 MiB** | Not a GPU total |

Independent NVIDIA snapshot at this moment:
**45°C, 3094 MiB allocated on the GPU, 4.4 W**.
The ~**792 MiB** difference between NVIDIA allocated
memory and the summed Ollama model `size_vram`
must **NOT** be assigned uncritically to a
third LLM or a specific process: runtime allocations,
CUDA/driver overhead, other GPU processes and
different measurement scopes/timestamps may contribute.

The user also ran **`ollama ps`**, which confirms
**both** model names were resident at the same
snapshot phase:

| Ollama model | `ollama ps` SIZE | Processor allocation | Context | Expiration at inspection |
| --- | --- | --- | ---: | --- |
| `qwen3.5:2b` | 3.0 GB | **37% CPU / 63% GPU** | 4096 | **8 min remaining** |
| `qwen3.5:0.8b` | 560 MB | **100% GPU** | 4096 | **8 min remaining** |

This **confirms concurrent model residency**, not
concurrent generation or an unsafe GPU temperature.
`ollama ps` SIZE includes the total model size
(including CPU-offloaded portions for 2b), whereas
`size_vram` reports the model portion in GPU memory.
The two values must not be added to estimate GPU
memory pressure. A large residual NVIDIA allocation
during an idle interval is therefore consistent with
both models being kept loaded.

**Remaining gate before accepting lifetime optimization:**
The user has **not yet enabled**
`SATOU_MODEL_LIFETIME_ENABLED=true` in a *live*
Satou session. The approximate 8-minute remaining
residency came from the existing legacy policy,
and does NOT imply the new 0/30s TTL was ineffective.

### Next bounded A/B smoke — no long benchmark

First capture `ollama ps` and
`/residency-status` with the flag OFF as a baseline.
Then in **CMD**, explicitly opt in to D2:

```bat
set SATOU_MODEL_LIFETIME_ENABLED=true
set SATOU_STICKY_ROUTER_ENABLED=true
set SATOU_TASK_CONTEXT_ENABLED=true
python main.py
```

Inside Satou, do only a few short requests:

```text
/residency-policy
/residency-status
!fast Berikan satu kalimat semangat.
/residency-status
!local Jelaskan arti primary key satu kalimat.
/residency-status
/exit
```

Run `ollama ps` **immediately** after
`!fast` to check whether the requested
`keep_alive=0` removes that model, and
after `!local` plus ~30 seconds of idle
time to check whether the chat model has
expired. If another process has its own
keep-alive, model retention can differ from
the requested lifetime. Record model
`load` time; aggressive unloading may
make repeated use noticeably slower.

Optional independent NVIDIA temperature/VRAM
monitoring is observation only. Do not run
a sustained thermal/throughput benchmark
or stop models during this stage.

Finally, return CMD to defaults:

```bat
set SATOU_MODEL_LIFETIME_ENABLED=
set SATOU_STICKY_ROUTER_ENABLED=
set SATOU_TASK_CONTEXT_ENABLED=
```

**D2 acceptance split:** offline logic and read-only
running-model diagnosis **PASS**. Actual live TTL
effectiveness, reduced VRAM baseline, load latency
trade-off and sustained-operation safety remain
**UNVERIFIED**. Keep PR Draft, default-OFF and unmerged.

## Live TTL smoke attempted with mixed shells — not a valid D2 opt-in test (2026-11-08)

The user attempted a live test while **mixing Windows CMD and PowerShell syntax**:

- In a PowerShell prompt (`PS C:\\...`), `Remove-Item Env:SATOU_STICKY_ROUTER_ENABLED` and `Remove-Item Env:SATOU_MODEL_LIFETIME_ENABLED` both returned **PathNotFound**: those variables were **already absent in that PowerShell process**; there was nothing to remove there.
- In a **CMD prompt** (`C:\\...`), `$env:SATOU_STICKY_ROUTER_ENABLED = "true"` and `$env:SATOU_MODEL_LIFETIME_ENABLED = "true"` both failed with **filename/directory/volume syntax** errors. Those are PowerShell-only assignments; they did not enable anything in CMD.
- Subsequent `/residency-policy` explicitly reported **OFF (default)**. Therefore this run **did not exercise** the opt-in `keep_alive=0/30s` feature, and persistence of a loaded fast or chat model cannot be counted as a D2 failure.

**New evidence after one explicit `!fast` and one `!local` chat with D2 still OFF:**

| Moment | Ollama reported loaded models | Summed `size_vram` | NVIDIA all-process allocation | GPU temp |
| --- | --- | ---: | ---: | ---: |
| Before requests | qwen3.5:2b, qwen3.5:0.8b | 2302 MiB | 3094 MiB | 45°C |
| After `!fast` | above + **embeddinggemma:latest** | **2951 MiB** | **3817 MiB** | 64°C |
| After `!local` | same three model names | **2951 MiB** | **3827 MiB** | 63°C |

The newly observed `embeddinggemma:latest` reports
**649 MiB** `size_vram`. This is consistent with
a separate embedding/semantic retrieval client
loading its model, but the logs **do not prove**
which Satou path or external process caused it.
It is **not** managed by D2's direct chat/stream
`keep_alive` policy. The NVIDIA peak ~3827 MiB
is ~93.4% of nominal 4096 MiB; this is a
**VRAM headroom warning**, not evidence of
thermal throttling or physical hardware failure.

The small 0.8b model also produced an off-topic
"Hollow Knight" themed response to a generic
encouragement request. This is a **model quality
and shared retrieval/context relevance** concern,
not proof that scoped model-routing broke.
A chat model's response to "primary key" included
an awkward statement about values not being
"refilled"; factual and wording quality need
separate evaluation, regardless of routing.

### Correct, minimal CMD retest (same CMD terminal)

The explicit `!fast` / `!local` commands do
**not require** the Sticky Router or TaskFrame flags,
so **enable only the D2 flag** to isolate the TTL
hypothesis. In the existing CMD window identified
by `C:\\...`, run:

```bat
set "SATOU_MODEL_LIFETIME_ENABLED=true"
echo %SATOU_MODEL_LIFETIME_ENABLED%
python main.py
```

Inside Satou:

```text
/residency-policy
/residency-status
!fast Berikan satu kalimat semangat tanpa menyebut permainan.
/residency-status
!local Definisikan primary key dalam satu kalimat.
/residency-status
/exit
```

In another terminal, run `ollama ps` **as soon as**
each reply completes, and once more after **at
least 30 seconds** after the `!local` reply
(without another chat request meanwhile).
Compare model names and VRAM to the initial
sample, and note whether any separate client
reloads embeddinggemma. Do **not** forcibly stop
the shared embedding or chat models as part
of this test.

Back in the **same CMD**, clear and verify:

```bat
set "SATOU_MODEL_LIFETIME_ENABLED="
echo %SATOU_MODEL_LIFETIME_ENABLED%
```

`echo` should display `true` before starting
and the literal variable placeholder after
deletion; reopening a new shell also means
you need to set the flag again. Never infer
activation from attempts that produced errors.

**If intentionally using PowerShell instead**:

```powershell
$env:SATOU_MODEL_LIFETIME_ENABLED = "true"
python main.py
Remove-Item Env:SATOU_MODEL_LIFETIME_ENABLED -ErrorAction SilentlyContinue
```

The D2 live TTL/VRAM-reduction acceptance gate
**remains PENDING**; the offline 1141-test PASS
and loaded-model status diagnostics remain valid.
Further architecture work should evaluate
the separate embedding model's residency and
background/Ollama clients, rather than assuming
the direct chat TTL controls the whole GPU.


## D2 enabled live smoke: fast TTL verified, chat expiry still pending — 2026-11-08

This is the first user-provided **correctly enabled** D2 request-level
lifetime test. In the same CMD session, the user ran:

```bat
set "SATOU_MODEL_LIFETIME_ENABLED=true"
echo %SATOU_MODEL_LIFETIME_ENABLED%
python main.py
```

`echo` returned `true`; `/residency-policy` showed
**fast: 0; chat: 30s**. This eliminates the prior CMD/PowerShell
environment mismatch.

| Checkpoint | /api/ps models | Ollama-reported VRAM sum | NVIDIA GPU allocation | GPU temperature |
| --- | --- | ---: | ---: | ---: |
| Before requests | `qwen3.5:2b`, `qwen3.5:0.8b` | 2302 MiB | 3094 MiB | 47°C |
| Immediately after `!fast` | `qwen3.5:2b`, `embeddinggemma:latest` | 2417 MiB | 2148 MiB | 67°C |
| Immediately after `!local` | `qwen3.5:2b`, `embeddinggemma:latest` | 2417 MiB | 3272 MiB | 62°C |

The user issued explicit short queries through both local roles.
Qwen3.5:0.8b completed one request (Ollama profile:
load 0.59s, prompt 0.76s, generation 0.72s,
48 tokens), then **disappeared from the loaded-model
snapshot**. This is positive real-world evidence for
the intended **fast `keep_alive=0` unload behavior**.
No separate `ollama stop` call was issued.

Qwen3.5:2b completed the next request (load 0.58s,
prompt 0.47s, generation 1.02s, 34 tokens)
and was still reported immediately after the request.
That is **consistent with `chat=30s`** but a
post-expiration observation (e.g. after 35–45
idle seconds) is **not included**. Therefore chat
expiry, typical later cold-start delays and any
sustained VRAM savings remain **PENDING**.

**Do not compare the two telemetry totals as if
they are identical measurements.** One observed
Ollama-reported `size_vram` aggregate is **2417 MiB**,
while one NVIDIA all-process GPU snapshot at a different
point reports **2148 MiB**. The difference (and the
increase to 3272 MiB later) is evidence that
the sources have different scopes, update timing
and memory accounting. Neither is a reliable
byte-by-byte attribution to a specific process
or proof of a guaranteed free-VRAM amount.

### Embedding-model source-code investigation

The checked-in `Assistant.reply` and
`reply_stream` call `_knowledge_context(prompt)`
for local requests **only when enabled** by
`SATOU_KNOWLEDGE_ENABLED` and
`SATOU_KNOWLEDGE_CONTEXT`. Within
`satou/tools/knowledge_manager.py`, knowledge
retrieval calls `SemanticKnowledgeIndex.hybrid_search`
only when `SATOU_KNOWLEDGE_SEMANTIC_ENABLED=true`,
`SATOU_KNOWLEDGE_RETRIEVAL_MODE=hybrid`,
and matching pre-indexed records exist.
That path can call the local Ollama embedding
model `SATOU_MODEL_EMBED`, default
`embeddinggemma`. In the current provider,
`Ollama.embed()` sends `/api/embed` with its
own explicit **`keep_alive="30s"`**.

This is a concrete **candidate explanation** for
`embeddinggemma:latest` appearing after local
chat despite D2 direct-chat TTL; however,
**the user-provided log does not show the runtime
knowledge flag values or an embedding request
trace**, and other clients/processes could
also load the same model. Do not claim a
unique causal origin until independently verified.

A safe read-only runtime configuration check,
printing only relevant booleans and model aliases
(**not passwords or private .env contents**):

```bat
python -c "from satou.settings import Settings; s=Settings(); print('knowledge:',s.knowledge_enabled,'context:',s.knowledge_context_enabled,'semantic:',s.knowledge_semantic_enabled,'retrieval:',s.knowledge_retrieval_mode,'embed_model:',s.embed_model)"
```

If the knowledge flags are OFF, investigate
other embedding paths or processes before
attributing model residency to knowledge retrieval.
Even if the flags are ON, the *individual*
embedding request still needs tracing to prove
causality. Do not turn off knowledge just to
make a VRAM statistic look favorable without
weighing the resulting retrieval-quality loss.

### Small next experiment, no additional stress load

In CMD (same terminal as Satou), enable only
`SATOU_MODEL_LIFETIME_ENABLED=true` and
verify `/residency-policy` is ON. After a
single `!local` reply, inspect `ollama ps`
soon after the response, then again after
**35–45 seconds idle**, without sending any
other inference request. In parallel, compare
only the *names* and times with the explicit
`/residency-status` snapshots. This test may
show the chat model expiring; if another process
renews it, the result is inconclusive rather
than proof the D2 implementation is broken.

The fast role is **validated for this narrow
live unload test**. D2 as a whole remains
Draft and default-OFF; chat expiry,
embedding-lifetime ownership, long-duration
resource planning, and model semantic quality
remain separate gates.


## D2 knowledge configuration and 2B cold-load observation — 2026-11-08

The user checked their actual `Settings()` in Windows CMD.
This is **runtime configuration evidence** (not speculation):

```text
knowledge: True
context: True
semantic: True
retrieval: hybrid
embed_model: embeddinggemma
```

This meets the configured feature gates for the **optional**
local semantic knowledge path in
`Assistant._knowledge_context` and
`knowledge_manager._retrieve`. With indexed
`embeddinggemma` vectors present,
`SemanticKnowledgeIndex.hybrid_search` calls
`semantic_search`, which calls
`embedder.embed(model, query.strip())`, and
the Ollama provider posts to **local `/api/embed`**
with `keep_alive="30s"`. Therefore the
embedding model appearing during local replies
has a concrete explanation supported by both
configuration and code. However, the submitted
runtime log does **not directly trace** the
actual `/api/embed` call and cannot definitively
exclude another Ollama client or confirm which
saved sources were selected.

The user correctly activated D2 in CMD:
`set "SATOU_MODEL_LIFETIME_ENABLED=true"`.
Satou printed **`fast: 0; chat: 30s`**.
One short explicit `!local` foreign-key reply
completed with:

| Profile stage | Observed duration |
| --- | ---: |
| `qwen3.5:2b` load | **7.21 s** |
| Prompt evaluation | **0.59 s** |
| Response generation | **1.23 s** |
| Three profile stages combined | **9.03 s** |
| Output | **40 tokens** |

A much larger model load duration than in
the previous warm short chats is consistent with
**cold model loading or reloading** under the
new short TTL (and/or Ollama memory pressure).
This is a measurable user-experience tradeoff:
the model generated quickly after its long load,
but the app may feel slow in voice/conversational
use. **One profile is insufficient to determine
typical latency, exact reason for the load,
or the optimal `chat` keep-alive.**

**Missing evidence:** The user exited Satou and
cleared the CMD variable after this request,
but did **not** supply `ollama ps` immediately
after the request and again following a
`35–45 s` idle interval. Thus the `chat=30s`
expiry gate remains **PENDING**; the correct
flag and model execution do not prove expiry.

**Product decision:** do not promote D2
`chat=30s` to production defaults.
Evaluate **0/30s** fast/chat against
a more interactive, bounded chat TTL
(e.g. `120s`) in short comparable
conversations and account for the
embedding model's separate TTL/VRAM.
No automatic model stop, forced GPU
test, cloud permission change, or
knowledge-feature disablement is justified
from this log alone. The router and
TaskFrame remain independent controls.

Recommended next **read-only** validation:
use a second CMD terminal to record
`ollama ps` immediately after one short
`!local` response and again after
`timeout /t 40` seconds **without any
new model/embedding request**. Optionally
compare with `/residency-status`.
A truly absent 2b model after the idle
interval would support successful expiry;
remaining residency could be caused by
another client or renewed keep-alive and
must be investigated, not assumed to be
a D2 defect.

**Important quality finding:** the generated
foreign-key definition included an
ungrammatical phrase and did not clearly
explain the reference to a key in another
table. Routing and TTL acceptance do
not guarantee factual correctness.


## D2 28-second remaining lifetime observed; 5.95s load on another turn — 2026-11-08

**New user-provided CMD evidence:**

First terminal, a manual `ollama ps` reported:

```text
qwen3.5:2b             3.0 GB   37%/63% CPU/GPU   4096    28 seconds from now
embeddinggemma:latest  681 MB   100% GPU          2048    20 seconds from now
```

A subsequent `timeout /t 40` log ends at
`Waiting for 0 seconds` and returns to the prompt.
**No second `ollama ps` snapshot is present.**
Consequently we have direct evidence that Ollama
advertised an approximately **30-second remaining
lifetime on the chat model** (consistent with
D2 `chat=30s`) and a separate shorter embedding
expiry; we **do not yet have direct post-idle
evidence of eviction**. Do not mark the exact
chat-model unload acceptance gate as passed.

In a separate CMD Satou session the user
explicitly set `SATOU_MODEL_LIFETIME_ENABLED=true`
and the CLI again reported `fast: 0; chat: 30s`.
One `!local` database-index question produced a
completed Qwen3.5:2b response with:

| Model stage | Reported duration |
| --- | ---: |
| Load | **5.95 s** |
| Prompt | **0.40 s** |
| Generate | **2.01 s** |
| Sum of reported model stages | **8.36 s** |
| Output | **78 tokens** |

The model-loading portion is **~71.2%** of that
8.36-second stage sum. This is another instance
of high load latency in a short request (previously
7.21s load / 9.03s stage sum on a different
question), consistent with cold/repeated loading.
It is **not causal proof** that the D2 TTL
alone causes all delay; the observed embedding
model, Ollama memory pressure, model state and
timing may matter. Do not interpret this as
a full end-to-end voice/desktop latency metric:
the profile excludes any UI, retrieval, STT
and TTS processing.

The 78-token reply about database indexes
contains a broadly relevant point about lookup
speed and extra storage, but it is verbose for
`secara singkat` and includes unnecessary
generalizations. This reinforces the separate
small-model instruction-following/conciseness
quality gap, which D2 resource scheduling
cannot fix.

**Disposition:** acceptance now includes
actual `ollama ps` **remaining TTL countdown
near 30s** and two relatively slow real-world
Qwen2b loading profiles with D2 active.
The precise `chat` eviction at expiration,
steady-state GPU allocation, and latency A/B
under `chat=120s` remain open gates. No
change to D2 default-OFF, production models,
tool/cloud permissions or model-unload policy.

**One final read-only confirmation** can be
performed entirely outside Satou: record
`ollama ps` immediately after a model reply;
then `timeout /t 40 /nobreak`, then **another**
`ollama ps`. Avoid further model requests in
between, which can renew lifetimes. If the
second list excludes `qwen3.5:2b`, chat
expiry is observed on that run; if still
present, determine whether another process
renewed the model. Do not forcibly stop
models just to obtain a passing snapshot.


---

## D2 post-idle Ollama expiry directly observed — 2026-11-08

**User-confirmed read-only CMD sequence:**

```text
C:\Users\William>ollama ps
NAME                     ... UNTIL
qwen3.5:2b               ... 28 seconds from now
embeddinggemma:latest    ... 19 seconds from now

C:\Users\William>timeout /t 40
Waiting for 0 seconds, press a key to continue ...

C:\Users\William>ollama ps
NAME    ID    SIZE    PROCESSOR    CONTEXT    UNTIL
```

**Observed:** After the 40-second idle interval, the
**Ollama loaded-model list was empty**. Both Qwen3.5:2b
and embeddinggemma had disappeared, matching their
previously reported remaining residency countdown.
The later additional `timeout /t 40` line was
unnecessary and does not change the observation.

**Acceptance decision:** User-run read-only evidence now
supports **chat model expiration after idle** and
**embedding model expiration after idle**, in addition
to the earlier observed **fast `keep_alive=0` unload**.
This establishes the intended limited **model lifetime
mechanism working in the tested Windows environment**.
It does *not* prove every model always expires at exactly
30 seconds, and it is not a guarantee against model
reload/TTL renewal by another Ollama client.

**What is still NOT tested/established:**
- Nvidia GPU all-process allocation after this empty
  `ollama ps` snapshot; do not claim a particular MiB
  GPU saving solely from Ollama's empty model list.
- Performance/latency A/B for chat TTL **30s vs 120s**;
  previous 5.95s/7.21s cold-load profiles are real but
  only two observations, and they do not isolate causality.
- Sustained voice use, cross-process resource ownership,
  or 24/7 thermal stability.
- Automatic extraction of reliable factual answers;
  model quality and knowledge retrieval remain separate.
- The source of a specific runtime embed request, though
  the active hybrid knowledge configuration makes it plausible.

**Milestone disposition:** v5.17-D2's *narrow functional
lifetime and diagnostic* acceptance **PASS**. Keep the
optional runtime flag **OFF by default** and Draft PR #23
unmerged while measuring latency/headroom tradeoffs
before choosing a comfortable interactive policy. The
next resource discussion should consider a configurable
chat TTL (e.g. 120s), embedding-model lifecycle
independence and prompt quality. No automated
`ollama stop`, model pull, clock/fan control or
cloud permission changes are warranted by this test.


---

## D2 bounded chat=120s experiment: configuration ON, warm reuse not yet measured — 2026-11-08

The user supplied two distinct CLI sequences. **Do not merge their
timestamps into a single post-request lifetime measurement.**

### A. Separate read-only `ollama ps` before opt-in session

First `ollama ps` reported **qwen3.5:2b**
(about **one minute** remaining) and
**embeddinggemma:latest** (**20 seconds**
remaining). After `timeout /t 40`,
a second `ollama ps` showed **only
qwen3.5:2b**, again displaying the coarse
label "About a minute from now".
This is consistent with embedding expiring
and chat remaining loaded, but the output
does not explain the renewed/coarsely rounded
chat deadline (e.g. another process could
have refreshed the model). It was captured
**before** the user showed the Satou
`chat=120s` opt-in settings; therefore it
must **not** be offered as direct proof of
120s retention in the new Satou session.

### B. Confirmed opt-in direct chat request

In a CMD shell, the user then ran:

```bat
set "SATOU_MODEL_LIFETIME_ENABLED=true"
set "SATOU_MODEL_KEEP_ALIVE_CHAT=120s"
python main.py
```

Satou `/residency-policy` explicitly reported
**fast: 0; chat: 120s**. A single
`!local Jelaskan fungsi database index secara singkat.`
reply completed with **qwen3.5:2b**:

| Stage | chat 120s run |
| --- | ---: |
| Model load | **6.46 s** |
| Prompt | **0.41 s** |
| Generation | **0.96 s** |
| Three-stage sum | **7.83 s** |
| Output | **38 tokens** |

The earlier `chat=30s` run on a similar
database-index question reported **5.95s
load / 0.40s prompt / 2.01s generation /
78 tokens** (three-stage sum **8.36s**).
The two requests differ in answer length,
model warm/cold state and possible external
loads. They are **not a controlled benchmark**
and do not demonstrate that 120s improves
first-answer latency. **Keep-alive acts after
a response**; any prospective benefit
comes from *subsequent warm reuse* before
expiry.

**Missing evidence:** The 120s-enabled
session contained **only one** `!local`
reply and no contemporaneous `ollama ps`
or second within-window local model reply.
No reliable conclusion about **warm
turn 2 load time**, 120-second expiry,
or net Nvidia freed VRAM is supported.

**Next minimum controlled comparison:**
Under one 120s-enabled CMD session, issue
one short `!local` prompt; immediately
issue a second *similarly short* `!local`
prompt before 120 seconds elapse; record
both `[Profile] load` times. Optionally
check `ollama ps` once between replies
and after an idle period. Do **not**
start another GPU stress benchmark or
download/unload models to force a result.
Prioritize subjective conversation
responsiveness and available VRAM, not
only the lowest average loading time.

**Disposition:** D2 functional TTL
acceptance remains PASS; the
`chat=120s` configuration is **verified
active**, but its **warm-hit benefit and
VRAM tradeoff remain PENDING**. The
production default flag stays OFF and
Draft PR #23 remains unmerged.


---

## D2 actual chat=120s warm-reuse acceptance — Windows 2026-11-09

**A real two-turn, single-session Windows CMD test has now been supplied**,
replacing the prior one-turn-only `chat=120s` evidence.

Configuration actually active in the same CMD:

```bat
set "SATOU_MODEL_LIFETIME_ENABLED=true"
set "SATOU_MODEL_KEEP_ALIVE_CHAT=120s"
python main.py
```

Satou reported `fast: 0; chat: 120s`. Two consecutive
explicit `!local` prompts ran through Qwen3.5:2b:

| Measured Ollama profile | First question: primary key | Second question: foreign key |
| --- | ---: | ---: |
| Model load duration | **8.72 s** | **0.57 s** |
| Prompt evaluation | **0.50 s** | **0.16 s** |
| Generation | **1.79 s** | **2.72 s** |
| Sum of three profile stages | **11.01 s** | **3.45 s** |
| Output tokens | **52** | **83** |

**Observed warm reuse:** second-turn model load was
**8.15s shorter** (~**93.5%** lower, approx 15.3×
smaller) than the first; the measured three-stage sum
fell by **7.56s** (~68.7%) despite the second answer
generating more tokens. This is a valid **single
session warm-hit acceptance**, not a statistical
average and **not end-to-end voice latency**.
The user's subjective note that first load felt
around 4 seconds differs from the **8.72s** value
in the concrete Ollama profile; use the latter for
technical comparison and treat user perception
separately.

**Independent `ollama ps` after the conversation**
reported `qwen3.5:2b` loaded (coarsely
"About a minute from now"), and
`embeddinggemma:latest` loaded with **21s**
remaining. After a later approx 40s timeout
(the log showed **9s remaining** in the first
display, followed by an unrelated mistyped
`out /t 40 /nobreak` command), a subsequent
`ollama ps` omitted embeddinggemma but
still showed Qwen3.5:2b. Another snapshot
reported the chat model at **47s remaining**.
This is consistent with a longer chat residency
and the embedding model's independent short
lifetime. Because the countdown text is rounded,
separate processes may refresh lifetimes, and
the user did not provide a >120s post-reply
idle expiration sample, it does **not**
establish exact 120s expiry.

**Semantic-quality findings stay separate
from the resource result.** The second
`!local` answer correctly described a foreign
key's relationship to a primary key in
another table, but unnecessarily appended a
generic disclaimer about having no live
access to the user's database. The primary
key response also added extraneous game and
transaction examples, rather than adhering
to the requested one-sentence concise
format. The model's answer length and
inference quality are not fixed by
model lifetime changes.

**Milestone interpretation:**
- [x] D2 offline and full Windows regressions;
- [x] Read-only local loaded-model telemetry;
- [x] Fast-role model `keep_alive=0` unload observed;
- [x] Chat (30s) and embedding post-idle eviction observed;
- [x] **Chat (120s) model warm reuse observed with a
      real faster second-turn load**;
- [ ] Exact `chat=120s` post-idle expiry and
      NVIDIA all-process freed VRAM measured;
- [ ] Repeated trials with matched tasks, and
      actual voice STT/LLM/TTS end-to-end latency;
- [ ] Attribution/cost of embedding residency
      under the enabled hybrid retrieval path.

**Recommendation for a future configurable profile:**
`fast=0` plus `chat=120s` is a plausible
**interactive** profile on this 4GB GPU.
It clearly benefits a quick second turn but
retains model memory longer during idle; do
not silently promote it to a production
default from a single two-turn test.
Retain `SATOU_MODEL_LIFETIME_ENABLED=false`
as current default. D2 PR stays Draft/unmerged,
and no forced Ollama stops or new background
GPU management are approved.
