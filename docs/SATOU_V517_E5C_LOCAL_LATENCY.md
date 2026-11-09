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

## Windows follow-up — 2026-11-09

New evidence from the user's local E5c branch:

- **E5b revalidation:** 18/18 focused tests passed, including the three
  real-stream exception contract tests added after the initial 15/15 run.
- **E5c first test run:** 16/17 tests passed, one assertion failed in
  `test_cloud_denial_and_deterministic_shortcuts_record_no_timing`.
- **Full suite before test correction:** 1,517 executed, one failure,
  six Windows symbolic-link skips, 34.555s. This is **not a green
  regression**.
- **Root cause (test fixture, not collector):** the test supplied
  `"2+2"` as if Satou's intentionally narrow arithmetic shortcut
  supported symbolic expressions. It does not: `arithmetic_reply`
  accepts `"2 tambah 2"`, so `"2+2"` correctly reached the local
  model and produced exactly one recorded completion. The test now
  uses a valid arithmetic phrase, asserts the `arithmetic` backend,
  and adds a separate assertion that a genuine local fallback IS counted.
  The corrected test still needs a fresh Windows run.
- **Observed live CLI smoke:** the initial timing report correctly
  showed zero samples. One explicit `!local` Qwen4B reply reported
  load 7.99s, prompt 1.09s, generation 1.94s, Ollama total 11.03s;
  one explicit `!fast` Llama3B reply reported load 9.76s,
  prompt 0.54s, generation 0.84s, Ollama total 11.15s. The tracker
  reported one successful local-model transition. These are **one-off
  observations**, not reliable median comparisons or end-to-end latency.
- **Acceptance remains pending** until focused and full regression
  pass after the test-only correction.

## Windows acceptance confirmed — 2026-11-09

A follow-up Windows PowerShell log confirms the corrected fixture was
fast-forward pulled successfully to E5c head `0ea5f36` (with
`4fd075c` test-only correction).

- `test_v517_e5c_local_model_latency.py`: **18 tests, OK** (0.008s).
  Both the supported deterministic phrase and the separate symbolic
  expression that properly reaches the LLM now pass.
- `python -m unittest discover -s tests -v`: **1,518 tests,
  OK (skipped=6)** in **37.833s**.
  Six skipped tests are Windows symlink-permission cases, not failed
  assertions.
- This follows successful **18/18** E5b focused revalidation including
  the three additional real-stream exception tests, and the earlier
  live E5c CLI smoke.
- No E5c runtime code needed changing to resolve the earlier failure:
  the faulty assumption was in the fixture, not the collector.
- **E5c acceptance achieved for automated suite and initial live
  read-only smoke.** Robust comparative latency or end-to-end voice
  performance remains unproven until repeated realistic measurements.

Next gate: collect a few paired, comparable explicit `!local` /
`!fast` runs and check prompt length, model load and switch ordering;
never call a winner or enable latency-based auto routing from the
initial one-sample report.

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

- [x] New E5b live-stream exception subclassing tests pass on Windows
- [x] Corrected E5c timing tests pass on Windows (18/18)
- [x] Full regression passes after correction (1,518 OK; 6 Windows skips)
- [x] Timing status shows no invented data before first completed local call
- [x] Completed local model calls update their own numeric summaries in smoke
- [x] Cancellation, failure, cloud denial and shortcuts pass the revised tests
- [x] TaskFrame switching and privacy boundaries pass E5c mocked tests
- [x] Optional live smoke produces Ollama timing values for both local models
- [x] All stacked PRs remain Draft; no automatic merge to `develop`

The next model decision must consider *both answer quality* from the
exploratory E4e human ratings **and** observed latency including repeat
switches. E5c intentionally performs observation only, not adaptive
routing policy changes.
