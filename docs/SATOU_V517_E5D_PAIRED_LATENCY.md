# Satou v5.17-E5d — Repeated Paired Local Latency Probe

**DRAFT / manual opt-in / no model-selection change.** E5d adds a
standalone, bounded comparison to inform later routing decisions. It
does **not** enable automated adaptive routing, change model settings,
or mutate the existing E5c RAM-only collector.

## Baseline from Windows (2026-11-09)

E5c was confirmed on the owner's Windows laptop:

- Focused E5c: **18/18 tests passed**.
- Full suite: **1,518 tests OK (6 skipped)**, 37.833s.
- Both models ran successfully with E5c enabled:
  - Qwen3.5 4B: Ollama load 7.99s; prompt 1.09s; generate 1.94s;
    total 11.03s.
  - Llama3.2 3B: Ollama load 9.76s; prompt 0.54s; generate 0.84s;
    total 11.15s.
- Only **one observation per model**; those values are *not* repeatable
  benchmarks or a sound basis for auto-selecting models. E4e quality
  findings are also from a limited human-reviewed set (not a model
  truth score).

E5d tests the specific question: **with a small 4GB VRAM laptop, is
frequent local-model switching slower than staying on the same model
for multiple turns?** The result is a descriptive local observation,
not causal proof of eviction or a guaranteed productivity gain.

## E5d design

`python -m scripts.e5d_latency_probe` is a **dry run**: it lists
the protocol without contacting Ollama or writing data.

Only the explicit `--run` option enables HTTP requests to the
**fixed loopback endpoint** `http://127.0.0.1:11434`.
Before generating, it asks the local Ollama installation for model tags
and aborts if either exact candidate is missing. No model pulls, no
package downloads, no cloud endpoints, no PC tools, no camera, no
screenshots and no memory DB interactions.

Pinned candidates:

- `qwen3.5:4b-q4_K_M` (CHAT)
- `llama3.2:3b` (FAST)

The *same one-line PUBLIC Indonesian SQL prompt* is used on every
request. Each request has exactly one user message and NO history.
Calls use `think=false`, `num_ctx=4096`,
`num_predict=96`, and the same explicit `keep_alive` value.

Two study blocks, each with the **same number of requests to each model**:

- `grouped`: CHAT CHAT CHAT, FAST FAST FAST
- `alternating`: FAST CHAT, FAST CHAT, FAST CHAT

With `--rounds 3`, there are exactly 12 calls (6 per model).
With `--rounds 2`, there are 8 calls (4 per model).
`--order grouped-first` is the default, while
`--order alternating-first` reverses the blocks to inspect order
bias in **separate deliberately initiated** runs.

Within-block switch counts are 1 versus 5 for rounds=3 (1 versus 3 for
rounds=2). These are model *requests*, not evidence of GPU eviction.
Both modes may be confounded by Ollama residency, background apps,
cooling and the time-varying state of the laptop.

The script computes per-block, per-model descriptive medians of:
Ollama load, prompt, generation, total duration; Python wall duration;
and median generated-token count (if provided). A model response is
**never printed, saved or used as context**. Only completed responses
with `done_reason=stop` and valid integer Ollama nanosecond stats
are included. There is **no automatic retry**: on any failure or
incomplete result, E5d aborts without a misleading partial summary.
No storage directory or JSON/CSV file is created by the script.

`--keep-alive 15s` is the default (also `0`, `30s` accepted).
A value of `0` requests model unloading on every turn and therefore
**does not measure ordinary switching cost**. 15s/30s modes can still
exceed a 4GB GPU's available VRAM and Ollama may offload to CPU.
No dedicated VRAM scheduler or safety certificate is implied.

## Acceptance protocol — Windows PowerShell

Pull only the feature branch; stacked Draft PRs stay unmerged:

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5d-paired-latency-probe

# Offline mock tests, no real model calls
python -m unittest discover -s tests -p "test_v517_e5d_latency_probe.py" -v
python -m unittest discover -s tests -v

# Review plan ONLY — no provider or model call
python -m scripts.e5d_latency_probe
```

If a test fails, stop and provide its traceback. Do not invoke
`--run` until automated tests are green.

Once tests pass and device conditions are suitable, optional **small**
live test. Verify that both exact names exist with `ollama list`
first. Close intensive GPU applications and avoid overheating.

```powershell
ollama list
python -m scripts.e5d_latency_probe --run --rounds 2 --order grouped-first --keep-alive 15s
```

This performs 8 local inference calls with the fixed public prompt
and may load a model multiple times. It will *not* modify Satou's
TaskFrame history or configuration. Do not force load if you are
currently short on available RAM/VRAM.

**Optional later order-reversal** (another manually approved set of
8 calls, not an automatic repeat):

```powershell
python -m scripts.e5d_latency_probe --run --rounds 2 --order alternating-first --keep-alive 15s
```

For a larger but still bounded sample after observing laptop health,
`--rounds 3` makes 12 local requests per explicit invocation.
Do not combine results across different `keep_alive` settings
without labeling the distinction.

Use existing `ollama ps` or Satou's `/residency-status` if separately
diagnosing model residency, and note if active models move between
CPU/GPU. The E5d probe does not query VRAM or temperature itself.

## Reading the result

Compare grouped vs alternating **within the same model**: the median
`load`, `total`, and `wall` durations may reveal a switching
penalty. Also compare generated-token counts before treating lower
generation time as superior model speed. With 2/3 observations per
condition, high variance is expected. Block order, warm-up, thermal
state and model residency are major confounders.

A high load_duration is not proof of cold-start type, and an
alternating penalty is not proof of exact VRAM eviction.
The CLI intentionally reports **no winner** or automatic routing
policy. Human-reviewed E4e quality and permission boundaries remain
separate decision criteria.

## Windows acceptance gates

- [ ] E5d focused mock tests pass
- [ ] Full regression passes with existing Windows symlink skips
- [ ] Default command makes zero Ollama/model calls
- [ ] Explicit --run checks installed names, never pulls missing models
- [ ] No response text, local memory or exception details in report
- [ ] One error stops experiment; no retry, cloud or tool execution
- [ ] Optional 8-call live run returns valid grouped/alternating summaries
- [ ] Optional reverse-order run interpreted cautiously
- [ ] PR remains Draft; no merge or default router change

Future **E5e routing policy** should only proceed after reviewing
realistic quality, latency, long-conversation handoff, and VRAM impact.
