# Satou v5.17-D1 — Configured Model Registry & Sticky Local Router

**Status:** DRAFT on `feature/v5-17-d-model-registry-sticky-router`,
stacked on v5.17-C2 Draft PR #21. **No Windows tests
or real-model evidence for D1 yet.** Defaults unchanged
unless the user explicitly opts in to the new flag.

## Scope

Satou remains **one assistant**, with one persona,
one TaskContextManager (when C is opted into), one
existing permission system, and replaceable local
Ollama inference backends. The v5.17-D1 change adds
a narrow, deterministic local **policy layer** to
the existing text and voice-stream answer paths.

This is **not yet** a true benchmark-optimized
multi-family model router or VRAM scheduler.

### 1. Static configured registry (no installed-state assertion)

The registry recognizes exactly two eligible local roles,
using only `SATOU_MODEL_FAST` and `SATOU_MODEL_CHAT`
from the existing settings.

| Role | Default configured model | Intended use | Qualification |
| --- | --- | --- | --- |
| `fast` | `qwen3.5:0.8b` | Short low-stakes creative phrasing | Small-model semantic quality has been inconsistent |
| `chat` | `qwen3.5:2b` | Default dialogue, reasoning, coding and TaskFrames | Baseline, not a guarantee of factual accuracy |

`/model-registry` prints **configured** model names
and conservative role descriptions. It does NOT call
Ollama, check whether those models are installed,
pull a model, load a model, or record prompts.
Use existing `/models` or `python main.py --doctor`
for explicit local installed-state checks.

Other candidates such as Llama 3.2:3B, Qwen3 4B
or specialist coder/vision models remain **candidates**
under A3 evaluation, NOT auto-enrolled by D1.
Changing models or installing new variants requires
a separate decision and a matched hardware/quality
evaluation. No evidence from only 10 A3 cases justifies
a general model winner.

### 2. Exact-match conservative automatic routing

If the new flag is ON, with no manual per-scope pin:

- **Normal task context:** `chat` (even for casual text).
- **General conversation:** `chat` by default.
- Only the following four exactly recognized, low-stakes
  phrases in general chat may be sent to `fast`:
  `ceritakan lelucon singkat`, `beri aku semangat singkat`,
  `buat satu pantun lucu`, `beri satu ide nama kucing`.
  Simple punctuation and capitalization are tolerated.
- If conversation changes from an automatic `fast`
  case to any other topic, it escalates to `chat`
  instead of repeatedly using 0.8B. After a
  successful normal `chat` request in general scope,
  its session-level preference is sticky `chat`.
- The automatic model decision is **committed only
  after the complete text/stream answer successfully
  enters conversation history**. Failed, truncated,
  cancelled or partial streams do not mark a
  routing preference as successfully handled.
- There is **no automatic cloud selection** under
  any user question, content, temperature or task.

A model route is a capability-policy choice,
**not an instruction to the model**. A model reply
cannot authorize a tool, a web request, a GPU setting,
or a new provider.

### 3. Manual per-task role pins (RAM only)

The user can explicitly pin `fast` or `chat` for
the active TaskFrame. If no TaskFrame is active,
the pin applies only to the **general** chat slot.
Task #1 and Task #2 can use different role pins,
but their text histories still belong to C's
independent TaskFrames, not to the LLM backends.

An explicit `!fast ...` or `!local ...` controls
**one turn** only and does not rewrite that pin.
`!cloud ...` still needs the **pre-existing cloud
opt-in and API key**; even if the model router is ON
it never silently grants remote access. If a task
is closed or the user runs `/reset`, its cached
selection/pin is forgotten. Context and routing
are both ephemeral across app restarts.

Pinning `fast` on a complex task may reduce
answer quality. This is intentional explicit
user control; not a quality recommendation.

### 4. Commands, side effects and privacy

| Command | Effect |
| --- | --- |
| `/model-registry` | Print configured model role list; safe when router OFF |
| `/model-status` | Print active general/task scope, manual pin and sticky state |
| `/model-preview TEKS` | Predict a route; no model, web, GPU sensor, private prompt echo or settings write |
| `/model-pin fast` | Manually pin current scope to fast local model |
| `/model-pin chat` | Manually pin current scope to chat local model |
| `/model-unpin` | Erase current scope's pin and return to default routing |
| `/task-switch ID` | Change C's transcript owner; this scope's model pin is restored |
| `/task-close ID` | Remove task's transcript and associated model policy |
| `/reset` | Clear ephemeral task contexts, general history and model preferences |

Commands are **text CLI only** and do not turn
spoken user text into a tool command. Status
and preview show model/role/reason, **not the
user's full question or a Task Brief**.

The additional opt-in D1 logic runs only for
`Assistant.reply()` and `Assistant.reply_stream()`,
covering direct chat text and voice answers. All
other model access (research extraction/reviews,
embeddings, web-result summarization, smart web
router, tool planning, voice warmup, direct Ollama
clients, standalone benchmarks and other processes)
retains its existing explicit model/policy.
No tool permission or web/search consent path
is modified by this PR.

### 5. Resource limitations

D1 does **not** automatically unload a model
from VRAM when it switches role. Ollama's existing
`SATOU_OLLAMA_KEEP_ALIVE=30m` setting still
controls how long a model may remain loaded.
Switching between `fast` and `chat` can cause
transient RAM/VRAM pressure, and user-observed
GPU memory residency after generation demonstrates
why D2 needs a bounded model-lifetime policy.
No thermal state is inferred from a route.

The separately opt-in v5.17-B Thermal Guard
remains the only new admission-level temperature
check on direct local LLM calls. This D1 router
does not bypass it, but B's existing limitations
remain: blocking non-streaming calls and unrelated
Ollama processes cannot be interrupted mid-call.
No claim of 24/7 GPU safety is made.

**Next D2 roadmap:** inspect local installed and
resident models on demand (read-only), implement
conservative single-owner model lifecycle and
keep-alive budgeting only after hardware
monitoring. Do not add `ollama pull` or
`ollama stop` automation without separate
explicit consent and tests.

## Windows validation — offline first

Use **CMD** to keep opt-in syntax unambiguous:

```bat
git fetch origin
git switch --track origin/feature/v5-17-d-model-registry-sticky-router
git pull --ff-only

REM Focused deterministic policy tests, NO Ollama/GPU/web
python -m unittest discover -s tests -p "test_v517_d_model_policy.py" -v

REM C2 context and B thermal compatibility tests
python -m unittest discover -s tests -p "test_v517_c_task_context.py" -v
python -m unittest discover -s tests -p "test_v517_b_reliability_thermal.py" -v

REM Full unit suite, no hardware benchmark
python -m unittest discover -s tests -v
```

The previous **C2** Windows baseline was **1081
tests: 1077 passed + 4 skipped**, with no failures.
D1 adds **34 tests**, therefore `1115 total`
is the *expected count*, not a claim of success.
An argparse error line within a deliberately
invalid parameter test is expected if its
case finishes `ok`.

If offline suites pass, user may explicitly enable
D1 for one short CLI session. Optional C2 context
may be enabled independently:

```bat
set SATOU_STICKY_ROUTER_ENABLED=true
set SATOU_TASK_CONTEXT_ENABLED=true
python main.py
```

Inside Satou, try **read-only routing first**:

```text
/model-registry
/model-status
/model-preview Buat satu pantun lucu
/model-preview Tolong debug Laravel inventory
/task-start CRM
/task-brief Aplikasi CRM Laravel; fokus inventory dan stock_movements PostgreSQL.
/model-preview Tolong debug Laravel inventory
/model-pin chat
/model-status
!fast Sebutkan fokus tugas kita dalam satu kalimat.
/model-status
/task-start Gaming
/task-brief Bahas game Hollow Knight.
/model-pin fast
/model-status
/model-preview Apa game kita?
/task-switch 1
/model-status
!local Apa fokus CRM kita dalam satu kalimat?
/task-close 2
/model-unpin
/model-status
/exit
```

After exiting, clear variables in the **same CMD**:

```bat
set SATOU_STICKY_ROUTER_ENABLED=
set SATOU_TASK_CONTEXT_ENABLED=
```

The `/model-preview` calls do not run
inference. Only explicit normal chat turns
load or use models; the sequence above invokes
a few brief direct calls, with no thermal
benchmark loop. Observe temperatures separately
if concerned about dual-model VRAM residency.

In **PowerShell** (not CMD), use
`$env:SATOU_STICKY_ROUTER_ENABLED = "true"`
and clear with
`Remove-Item Env:SATOU_STICKY_ROUTER_ENABLED`.

## Acceptance gates (pending)

- [ ] New D1 offline suite passes on user Windows
- [ ] Full unit suite passes, with expected Windows symlink skips only
- [ ] C2's 35 tests and B's 26 tests remain green
- [ ] Registry/preview/status never call models or print private prompts
- [ ] Real TaskFrames maintain history across pinned / explicit model routes
- [ ] Explicit cloud remains blocked without pre-existing permission
- [ ] Model failures/cancellations do not establish sticky success
- [ ] GPU/VRAM under safe short live switching is monitored when relevant
- [ ] No unexpected model downloads, shell actions, cloud requests,
  database migrations, automatic GPU controls or default model changes

Until then, keep PR **DRAFT** and
`SATOU_STICKY_ROUTER_ENABLED=false`.
