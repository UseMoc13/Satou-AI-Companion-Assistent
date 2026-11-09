# Satou v5.17-E5b — Guided Local Fallback (default OFF)

**Draft / stacked on E5a #35.** This phase handles a failed direct
Ollama reply conservatively. It does **not** automatically rerun the
request or change providers.

## Verified E5a input from user Windows (2026-11-09)

- E5a focused: **15/15 pass**.
- Full regression: **1482 tests, OK, 6 Windows symlink skips**.
- Real TaskFrame handoff: `!local` Qwen3.5 4B understood Hollow Knight;
  `!fast` Llama3.2 3B correctly recalled Hollow Knight in its response.
- One real run's reported Ollama timing:
  Qwen4B `load=8.24s, prompt=1.12s, generate=2.87s`;
  Llama3B `load=5.78s, prompt=0.66s, generate=0.94s`.
  These are **single observations**, not a stable cold-start benchmark.
- The `/e5-status` local diagnostic showed the successful last local
  model in the Gaming task as `llama3.2:3b`. No erroneous tool claims.
- E5a #35 remains Draft/unmerged. E5b intentionally avoids new
  automatic model switching until recovery and safety properties are proven.

## Post-acceptance streaming hardening (pending Windows retest)

A code review after the initial 15/15 E5b Windows acceptance found
that genuine Ollama streaming errors use `StreamProviderError`,
which originally inherited directly from `RuntimeError`. E5b
intercepts `ProviderError`; the original mock tests did not reveal
this mismatch. The live streaming exception now inherits from
`ProviderError`, and stream startup clears stale prior `last_stats`
and `last_done_reason`. A length-limit streaming completion records
`last_done_reason="length"` before raising. Three targeted offline
tests cover the **actual streaming exception class**. These changes
still require new Windows confirmation: the historical 15/15
acceptance applies to the **previous** revision.

## Scope

`SATOU_E5_FAILURE_ADVISOR_ENABLED=false` by default.
Only when **both** this flag and `SATOU_E5_MULTIMODEL_ENABLED=true`
are explicitly enabled:

1. A direct **nonstreaming** Ollama `ProviderError` is noted in a
   separate RAM-only tracker scoped to the current general chat or
   explicitly active TaskFrame. A validated `last_done_reason=length`
   is classed `generation_limit`, otherwise `provider_error`.
2. A direct **streaming** Ollama `ProviderError` from consuming stream
   tokens is similarly noted; prior voice/audio tokens may already
   have been emitted, so there is **no blind retry**. A stream that
   terminates empty also notes `provider_error`.
3. The tracker stores **only a model tag and two-valued failure class**.
   No prompt, response fragment, exception message, URL, personal
   memory, model-produced tool state, or credentials are stored.
4. A successful **completed local** reply clears the last failure only
   for its own scope. Cancels do not store new failures or commit a
   partial assistant answer. Task closure and `/reset` clear their data.
5. `/e5-fallback-status` is offline, read-only, no hardware or model
   probe. On failure it explains manual next steps. If Qwen4B failed
   with a provider error, an explicitly repeated *noncritical*
   prompt with `!fast` is possible; if Llama3B failed, `!local`
   is possible. If generation was truncated, prefer shorter output
   or manually revisiting the token cap rather than switching blindly.
6. No prompt is saved for rerun, so the user must deliberately
   re-enter it. No automatic cloud fallback, no Ollama pulls/stops,
   no retry after a side-effecting tool action, and no new permission
   capability. Tool permission checks are outside this module.

This is a diagnostic guidance mechanism, not guaranteed failover,
autonomous recovery, or semantic/task classification.

## Windows PowerShell validation

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5b-guided-local-fallback

# Offline, mock-based, no Ollama:
python -m unittest discover -s tests -p "test_v517_e5b_guided_fallback.py" -v
python -m unittest discover -s tests -p "test_v517_e5a_multimodel_handoff.py" -v
python -m unittest discover -s tests -v
```

**Stop and share the failing traceback** if any test fails.

Only after those pass, optional local CLI smoke:

```powershell
$env:SATOU_E5_MULTIMODEL_ENABLED = "true"
$env:SATOU_E5_FAILURE_ADVISOR_ENABLED = "true"
$env:SATOU_TASK_CONTEXT_ENABLED = "true"
$env:SATOU_RESOURCE_PROFILE = "low-memory"
python main.py
```

Inside Satou (no model execution or failure injection needed):

```text
/e5-fallback-status
/e5-status
/task-start Gaming
/e5-fallback-status
/model-preview Jelaskan normalisasi database
/task-pause
/e5-fallback-status
/reset
/e5-fallback-status
/exit
```

Do **not** deliberately crash, overheat, starve or force-download
models to test error cases; mock-based tests already exercise failures.

Clean up environment when done:

```powershell
Remove-Item Env:SATOU_E5_MULTIMODEL_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_E5_FAILURE_ADVISOR_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_TASK_CONTEXT_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_RESOURCE_PROFILE -ErrorAction SilentlyContinue
```

## Acceptance

- [ ] E5b focused tests pass on user's Windows
- [ ] E5a focused and full regression remain green
- [ ] OFF state preserves previous behavior and default model settings
- [ ] No personal prompt or provider exception text in status/tracker
- [ ] No automatic retry, cloud fallback, model pull/stop, tool execution
- [ ] Task IDs, cancellation and truncated responses are isolated
- [ ] Optional harmless `/e5-fallback-status` live smoke succeeds
- [ ] Do not merge prior stacked Draft PRs without approval

Future routing improvements should be benchmark-driven and separately
tested for VRAM cold-start cost, long-conversation context integrity,
and strict tool/permission isolation. E5b does not claim to solve
cold-start latency on the user's RTX 3050 4GB laptop.
