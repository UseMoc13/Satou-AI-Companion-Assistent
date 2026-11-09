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

## Windows E5d acceptance and initial benchmark — 2026-11-09

The owner ran E5d on Windows 11 and provided the terminal log:

- Branch `feature/v5-17-e5d-paired-latency-probe` checked out successfully.
- Focused E5d tests: **16/16 passed** (0.008 seconds).
- Entire project suite: **1,534 tests OK, 6 Windows symlink skips**
  (31.062 seconds), zero failures/errors.
- Dry run: 12 planned calls / **zero actual Ollama calls**.
- Installed model IDs shown by `ollama list` match the E4e historical
  digest prefixes: `qwen3.5:4b-q4_K_M` / `d8b0f5e9760c`,
  `llama3.2:3b` / `a80c4f17acd5`. This is a listing,
  not an independent runtime attestation of every generated response.
- One explicit live `--run --rounds 2 --order grouped-first
  --keep-alive 15s` finished **8/8** requests. No incomplete
  responses or failed models were reported.

### First observed results (seconds)

| Block | Model | Load per request | Ollama total per request | Median load | Median total | Median wall | Median eval tokens |
|---|---|---|---|---:|---:|---:|---:|
| Grouped | Qwen4B | 7.69, 0.90 | 10.40, 3.03 | 4.29 | 6.71 | 6.72 | 32.5 |
| Grouped | Llama3B | 5.98, 0.57 | 6.91, 1.49 | 3.28 | 4.20 | 4.20 | 48.5 |
| Alternating | Qwen4B | 8.84, 8.84 | 10.87, 10.77 | 8.84 | 10.82 | 10.83 | 26.5 |
| Alternating | Llama3B | 0.64, 6.01 | 1.58, 6.71 | 3.33 | 4.15 | 4.17 | 42.5 |

The **second consecutive** request on Qwen4B has load 0.90s
versus 8.84s on both alternating Qwen4B requests. Llama3B has
a 0.57s consecutive load, while the second alternating Llama3B
request had 6.01s load after Qwen4B. This is a meaningful
*observed association* with switching/residency, NOT confirmation
that the full latency difference is caused by VRAM eviction.

Important limitations:
- The alternating block begins immediately after a grouped Llama3B
  completion, so its first Llama3B request is still warm (0.64s).
- Grouped includes each model's first cold-ish call, which makes
  grouped medians misleading when interpreted as steady-state latency.
- Ollama's model file sizes (3.3 GB Qwen4B, 2.0 GB Llama3B) sum to
  roughly 5.3 GB, beyond the laptop's nominal 4 GB dedicated GPU
  memory, but this is **not** proof of actual GPU placement/offload.
- Sample is **2 per model/block** with a single block order and
  potentially variable output lengths (medians of 26.5-48.5 tokens).
- Neither thermal state, competing processes, nor GPU/CPU split was
  measured by E5d.

**Next validation:** one separate manual **alternating-first** run
using the *same* `--rounds 2 --keep-alive 15s`. Compare the two
orders before considering a workload-aware sticky routing policy.
Do not enable auto-selection, automatic provider retries or cloud
fallback based only on this first data set.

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

- [x] E5d focused mock tests pass (16/16 on Windows)
- [x] Full regression passes (1,534 OK, 6 Windows symlink skips)
- [x] Default command makes zero Ollama/model calls (dry-run output)
- [x] Explicit --run checks installed names; both candidates found
- [x] No response text, local memory or exception details in observed report
- [x] Mock tests cover abort-without-retry/cloud/tools behavior
- [x] Optional 8-call live grouped-first run returns valid summaries
- [ ] Optional reverse-order run to check block-order dependence
- [x] PR remains Draft; no merge or default router change

Future **E5e routing policy** should only proceed after reviewing
realistic quality, latency, long-conversation handoff, and VRAM impact.
