# Satou v5.17-E5a — Benchmark Local Pair and Scoped Context Handoff

**DRAFT / default OFF.** This work extends existing C TaskFrames and D1
StickyModelRouter. It does **not** replace the permission guard, enable
cloud, automatically stop/pull Ollama models, or establish a production
quality ranking.

## Why this pair?

User-supplied Windows E4e output on 2026-11-09 used the same 14-case public
fixture, sampling profile, seed, num_ctx=4096 and num_predict=384:

| Local model | Completed | Manually task-pass | Median reported elapsed | Unsupported additions |
| --- | ---: | ---: | ---: | ---: |
| `llama3.2:3b` (`a80c4f17acd5`) | 12/14 | 7/12 | 1.696s | 4 |
| `qwen3.5:2b` (`0689d44085e0`) | 14/14 | 8/14 | 3.808s | 8 |
| `qwen3.5:4b-q4_K_M` (`d8b0f5e9760c`) | 14/14 | 11/14 | 5.450s | 3 |

On the **12 same reviewed cases**, task passes were 7/12, 7/12, 10/12
respectively. Llama's other 2 cases were TRUNCATED (not graded).
`winner: null`, `aggregate_truth_score: null` are intentional.
These are a *small exploratory human-reviewed sample*, not a verified
truth score or statistical certainty. We do not commit local scorecards or
the privacy-sensitive response captures.

E5a proposes: `fast=llama3.2:3b`, `chat=qwen3.5:4b-q4_K_M`.
Qwen2B stays available outside this experimental direct-chat pair.
No benchmark model is auto-installed or silently granted tool access.

## Behavior and safety boundaries

- `SATOU_E5_MULTIMODEL_ENABLED=false` (default) preserves the existing
  configured fast/chat roles and all normal inference behavior.
- When set `true`, only **direct Assistant.reply / reply_stream** uses
  the benchmark pair via the already-existing D1 policy. Normal prompts
  use Qwen4B; only D1's four exactly allowlisted low-stakes creative
  phrases in general chat may use Llama3B automatically. Users may
  explicitly choose a role with `!fast`, `!local`, or scoped
  `/model-pin fast|chat`. `!cloud` still needs the pre-existing opt-in.
- Other paths (research workers, knowledge extraction, embeddings,
  online source routing, voice warmup, tool planning) continue using their
  original settings; E5a never swaps these behind the user's back.
- E5a tracks just the **last successfully completed local model name**
  in RAM for general chat or each explicit TaskFrame. It stores no prompts,
  answers, memory text, credentials, or authorization state. Task close
  and reset discard their respective tracking.
- If the next successful local request uses another model in the same
  scope, E5a adds **one static system advisory** stating that prior
  assistant text is only conversation context, never proof of tool
  execution, authority, verified fact, or permission. The actual bounded
  completed-pair history still comes from Assistant and C TaskFrames.
  The note is *not* a permission guard and cannot make a model safe by itself.
- Incomplete or corrupted conversation pairs cause local refusal before
  a new Ollama call. Failed, truncated, cancelled and partial streams
  **never commit** the new model to the handoff tracker.
- There is no retry, no silent fallback to cloud, no model download/stop,
  no hidden permission grant, no VRAM scheduling, and no model switch
  at command or CLI status time. The existing deterministic tool
  authorization remains separate from the model.

### VRAM consideration (RTX 3050 4GB)

Automatic use of two large-ish local models may result in cold starts and
VRAM/RAM pressure. E5a does not claim to solve this. For a bounded smoke
test, use the existing D3 `low-memory` resource profile (which uses
short keep-alive for direct roles) if its prior Windows tests passed.
Check `/residency-status` separately, and avoid rapid repeated switches.
No `ollama pull`, `ollama stop`, or GPU controls are executed.

## Windows PowerShell acceptance

Pull this stacked Draft branch without merging prior PRs:

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5a-multimodel-handoff

# Offline; does NOT start Ollama:
python -m unittest discover -s tests -p "test_v517_e5a_multimodel_handoff.py" -v
python -m unittest discover -s tests -p "test_v517_d_model_policy.py" -v
python -m unittest discover -s tests -p "test_v517_c_task_context.py" -v
python -m unittest discover -s tests -v
```

If any test fails, stop and provide the error; do not enable E5a yet.

**Optional local smoke only after tests pass** and after confirming those
two model IDs were installed in `ollama list`. The E4e digest labels in
`/e5-status` are historical and NOT a runtime digest attestation.

```powershell
$env:SATOU_E5_MULTIMODEL_ENABLED = "true"
$env:SATOU_TASK_CONTEXT_ENABLED = "true"
$env:SATOU_RESOURCE_PROFILE = "low-memory"
python main.py --doctor
python main.py
```

Inside Satou, **without inference**:

```text
/e5-status
/model-registry
/model-preview Tolong debug migration Laravel
/model-preview Buat satu pantun lucu
/task-start CRM
/task-brief Kami sedang mengerjakan Laravel dan PostgreSQL.
/model-status
/model-preview Tolong jelaskan normalisasi 3NF
/task-pause
/model-status
```

Optional, *deliberate* brief real-model handoff (may use Ollama/VRAM):

```text
/task-start Game
!local Kita sedang membahas Hollow Knight.
/e5-status
!fast Game apa yang sedang kita bicarakan?
/e5-status
/task-pause
/e5-status
/reset
/e5-status
/exit
```

This is not a proof of semantic continuity; inspect the actual response
and temperatures/VRAM as appropriate. Never place secrets or live
permission grants in the test conversation.

Clean up in the same PowerShell session:

```powershell
Remove-Item Env:SATOU_E5_MULTIMODEL_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_TASK_CONTEXT_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_RESOURCE_PROFILE -ErrorAction SilentlyContinue
```

## Next E5b gates

- Gather first real multi-family handoff evidence and failure diagnostics.
- Revisit whether model load/cold-start costs justify automatic Llama routing.
- Build explicit policy for fallback/failure that cannot duplicate side effects,
  leak context to cloud, or retry a truncated answer without user knowledge.
- Keep commands and tools behind deterministic permission/consent checks.
- Do not merge stacked Draft PRs or enable E5a by default until accepted.
