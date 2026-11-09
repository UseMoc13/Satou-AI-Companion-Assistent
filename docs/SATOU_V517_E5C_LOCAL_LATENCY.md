# Satou v5.17-E5c — Bounded Local Model Latency Observability

**Experimental / Draft / default OFF.** This stage follows accepted E5b
core tests and a small streaming-exception hardening fix. It measures
local model-load overhead without new instrumentation that could slow
the Windows laptop or leak conversation data.

## Evidence motivating this stage

User-reported 2026-11-09 acceptance:
- **E5b:** 15/15 focused tests passed.
- **Full suite:** 1,497 tests OK, six Windows symlink skips, 27.496 seconds.
- `/e5-fallback-status` worked with both E5a and E5b enabled:
  no failures recorded on the active scope.
- Earlier E5a explicit Qwen4B → Llama3B switch preserved the topic
  *Hollow Knight*. Observed single-call Qwen4B load 8.24s, Llama3B
  load 5.78s. **These single observations are not steady-state medians.**

### Discovered hardening issue

The live Ollama streaming module used `StreamProviderError(RuntimeError)`,
but the E5b tracker catches `ProviderError` from its direct model path.
Consequently a real stream transport/length failure would not be
classified by E5b, even though mock-based E5b tests had passed. This
has been corrected in **both** stacked E5b and E5c branches:
`StreamProviderError(ProviderError)`, clear stale `last_stats`
at stream start, and retain `last_done_reason=length` for the guarded
failure report. Three offline tests were added on both branches.
**User Windows validation of this new fix is still required.**

## E5c scope

`SATOU_E5_LOCAL_TIMING_ENABLED=false` by default and **requires**
`SATOU_E5_MULTIMODEL_ENABLED=true` to do anything.

Only after a **completed local direct text or streaming reply**
is committed to Satou's normal conversation history:

1. Count one successful completion for `qwen3.5:4b-q4_K_M` or
   `llama3.2:3b`, no matter whether Ollama returned timing metadata.
2. If the Ollama `last_stats` map includes valid integer nanosecond
   durations for `total_duration`, `load_duration`,
   `prompt_eval_duration`, `eval_duration`, append those **four
   numeric durations** to a RAM-only deque of up to 12 samples per model.
   If statistics are missing, malformed, negative or unrealistically
   large, skip the timing sample rather than report invented times.
3. Count transitions between successfully completed local model tags
   in this Satou process. This is the order of *successful local replies*
   and does not establish which Ollama models are currently resident.
4. Expose `/e5-timing-status` offline and read-only. Print counts,
   medians, and the number of recent samples with `load>=2s`.
   **2s is merely a diagnostic heuristic**, not evidence of a verified
   cold start, VRAM eviction, thermal throttle, or model benchmark rank.
5. `/reset` discards all observations. Task close does NOT erase the
   global machine/model latency summary, because GPU usage is shared
   across tasks. The collector never stores TaskFrame IDs.
6. No prompts, model responses, tool actions, URLs, source text,
   tokens, credentials, paths, permission states, GPU snapshots,
   telemetry files, or cloud call traces are retained by this collector.
7. No additional Ollama request, scheduler, web search, background
   sampling, streaming retry, file save, model pull/unload, or action
   permission is created.

Durations are **Ollama's reported phase timings**, not full
end-to-end latency: they exclude other components such as STT, TTS,
CLI construction, rendering, and network/driver overhead. Hardware
and memory pressure must be investigated separately using existing
D2 residency diagnostics; E5c does not change those.

## Windows acceptance commands

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5c-local-latency-observability

# Must pass; offline and uses mocks (no Ollama model download/calls):
python -m unittest discover -s tests -p "test_v517_e5b_guided_fallback.py" -v
python -m unittest discover -s tests -p "test_v517_e5c_local_model_latency.py" -v
python -m unittest discover -s tests -p "test_v517_e5a_multimodel_handoff.py" -v
python -m unittest discover -s tests -v
```

**Do not enable E5c if any test fails.** First share the relevant
stack trace; the error may indicate a live-stream regression.

Optional short and harmless CLI smoke only if tests pass:

```powershell
$env:SATOU_E5_MULTIMODEL_ENABLED = "true"
$env:SATOU_E5_LOCAL_TIMING_ENABLED = "true"
$env:SATOU_E5_FAILURE_ADVISOR_ENABLED = "true"
$env:SATOU_TASK_CONTEXT_ENABLED = "true"
$env:SATOU_RESOURCE_PROFILE = "low-memory"
python main.py
```

Inside Satou, no model inference necessary for the initial read:

```text
/e5-timing-status
/e5-fallback-status
/e5-status
```

Optional, explicit **short** comparison: ensure both models were
already installed; no automatic `ollama pull`:

```text
!local Jawab satu kalimat tentang database SQL.
/e5-timing-status
!fast Buat satu pantun pendek.
/e5-timing-status
!local Jawab satu kalimat tentang database SQL.
/e5-timing-status
/reset
/e5-timing-status
/exit
```

Inspect the *reported* load and total times before proposing auto
model switching. No manual fact accuracy benchmark is claimed by E5c.
Use `ollama ps` / existing `/residency-status` separately if needed.

Cleanup after the session:

```powershell
Remove-Item Env:SATOU_E5_MULTIMODEL_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_E5_LOCAL_TIMING_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_E5_FAILURE_ADVISOR_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_TASK_CONTEXT_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_RESOURCE_PROFILE -ErrorAction SilentlyContinue
```

## Acceptance gates

- [ ] New E5b live-stream exception subclassing tests and E5c
      timing tests pass on user's Windows
- [ ] Full regression remains green
- [ ] Timing status shows no invented data before first completed local call
- [ ] Completed local model calls update only their own numeric summaries
- [ ] Cancellation, failure, cloud denial and non-LLM shortcuts add no data
- [ ] Switching TaskFrames does not introduce prompt/permission leakage
- [ ] Optional live smoke produces trustworthy Ollama timing values
- [ ] All stacked PRs remain Draft; no automatic merge to `develop`

The next model decision must consider *both answer quality* from the
exploratory E4e human ratings **and** observed latency including repeat
switches. E5c intentionally performs observation only, not adaptive
routing policy changes.
