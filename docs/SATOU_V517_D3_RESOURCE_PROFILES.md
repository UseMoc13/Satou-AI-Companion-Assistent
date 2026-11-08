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

- [ ] New D3 35/35 focused offline tests on user Windows
- [ ] Stacked D2/D1/C2/B and full regression pass
- [ ] Profile commands never call Ollama/remote web/GPU or write config
- [ ] Effective TTL goes to direct text and streaming local chat
- [ ] Automatic hybrid knowledge query embeds honor selected TTL
- [ ] Default-OFF preserves provider and D2 behavior
- [ ] Runtime profile change leaves TaskFrame history and cloud permissions intact
- [ ] Short real warm-chat and low-memory embedding samples demonstrate tradeoffs
- [ ] No claim of freed GPU VRAM without independent NVIDIA snapshot
- [ ] No automatic stop/pull, background monitoring, thermal defaults or merge

**Keep PR Draft, default OFF, stacked on D2 #23.**
D3 validates explicit resource decisions and
existing-provider compatibility. Automatic
multi-model scheduling would require a separate,
well-scoped future milestone and user approval.
