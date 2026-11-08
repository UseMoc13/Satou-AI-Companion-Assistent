# Satou v5.17-B — Generation Reliability + Opt-in Thermal Admission

**Status:** draft, not merged, **Windows regression pending**. Based on
`feature/v5-17-a3-cross-family-evaluation` (Draft PR #19).
This adds protective infrastructure, **not a new model or benchmark winner**.

## What changed

### 1. Non-streaming generation completion

`satou.providers.ollama.Ollama.chat` now checks Ollama's
`done_reason` before returning generated text. When the Ollama API
returns `length`, the partial reply is **not returned**. It raises
`ProviderError` with the hint to request a shorter answer or update
`SATOU_MAX_TOKENS`; no partial model answer is printed in the error.

`Assistant.reply()` only appends to `history` or optional memory logging
after the provider returns normally. This prevents a length-truncated
non-streaming reply from becoming an authoritative completed turn.
Unknown explicit completion reasons and `done=false` also fail closed.

**Compatibility:** old test mocks that omit `done_reason` remain accepted
for legacy API-contract compatibility, but are labelled internally as
`last_done_reason=None` (unconfirmed); live Ollama should report
`stop` or `length`. The streaming adapter already rejected
`done_reason=length` in prior versions. The default token limits
remain unchanged (`SATOU_MAX_TOKENS=128`,
`SATOU_VOICE_MAX_TOKENS=256`); this change does **not**
retry truncated output automatically or invent missing text.

### 2. Thermal admission guard — opt in only

`satou/core/thermal_guard.py` adds local-only sensor snapshots via a
hard-coded `nvidia-smi` executable and allowlisted command arguments
using `subprocess.run(shell=False)`, a 2-second timeout, bounded
parsing, and **no raw error output**.

When `SATOU_THERMAL_GUARD_ENABLED=true` (default false), the
single-assistant guard checks temperature before these paths:
- `Assistant.reply()` direct local Ollama generation (text + non-stream voice)
- `Assistant.reply_stream()` direct local Ollama generation
- `VoiceEngine.warmup()` Ollama model preloading

It admits **one direct LLM inference at a time** per Assistant object,
and closes the reservation on success, exception, cancellation or
generator close. This limits accidental concurrent direct requests
without adding a background scheduler or mutating GPU state.

While an admitted **token stream is actively yielding**, an extra
temperature checkpoint is attempted approximately once every
5 seconds. Reaching stop temperature during streaming raises
`ThermalGuardError`, aborts the rest of the stream, and prevents
the unfinished turn from being committed to conversation history.
Tokens already emitted/audio already played cannot be retracted.

| Policy threshold | Default | Behavior |
| --- | ---: | --- |
| Warn | 80 C | Admit but recommend observing load |
| Stop | 85 C | Reject new inference / abort at periodic streaming check |
| Resume | 75 C | Allow new inference after a stop/cooldown latch |

These are **user-defined conservative policies** for the current
workstation, NOT Nvidia damage/slowdown thresholds.
The user's Nvidia driver reported 87 C thermal management target,
97 C slowdown, 100 C shutdown; **97/100 C are never recommended
operating setpoints**. The 85 C stop policy is intentionally below
the driver's thermal target. Adjust only after reviewing machine
cooling and testing.

**Fail closed:** if guard is enabled but NVIDIA telemetry is missing,
malformed or times out, new directly guarded local inference is denied
rather than silently bypassing the policy. Normal deterministic
non-LLM shortcuts and optional cloud routing are unaffected by this
local-only check; **this guard does not itself authorize cloud calls**.

**Limitations, especially for long-running tasks:**
- Sensor snapshots at request admission; no hard real-time interrupt
  for a blocking **non-streaming** Ollama request already in flight.
- Streaming samples happen between tokens, not during a stalled
  network/model call. A max of ~2 seconds may be spent reading the
  sensor at each checkpoint.
- Other Ollama access paths (manual research, embeddings, direct
  provider use, standalone benchmarks, independently constructed
  Assistant instances, and external processes) are **not** protected
  by this per-Assistant gate. It is not a system-wide GPU scheduler.
- Does not control CPU temperature, fan curves, GPU power limits,
  VRAM peak, or 24/7 stability; a baseline and a monitored sustained
  workload are still needed. Never claim it eliminates heat damage.
- No power/driver configuration changes, no automatic `ollama stop`,
  no idle unloading, no downloading models, no scheduling tasks.
- Short answers may finish before the next 5-second streaming check.
  In that case preflight was the only sensor observation.

These gaps belong to future v5.17-D resource scheduling and an
explicitly tested watchdog, not to silent changes in this draft.

### 3. Local-only diagnostics

`/thermal-status` in `python main.py` reads one NVIDIA snapshot
and reports current device temperature / used VRAM / power. It is
read-only and works even with thermal admission **OFF**.

`python -m scripts.thermal_check` is a separate bounded monitor.
It never starts Ollama or contacts cloud/web and never stores raw
data to disk. Available options:

```bat
python -m scripts.thermal_check
python -m scripts.thermal_check --samples 6 --interval 3
```

The second command takes 6 samples with 3-second intervals
(15 seconds between first and last). Counts must be 1-30 and
intervals 1-30 seconds. Exit code 2 indicates one or more failed
sensor reads; exit code 0 means readable snapshots, **not**
a certification of long-term temperature safety.

## Windows validation sequence (before enabling)

```bat
git fetch origin
git switch --track origin/feature/v5-17-b-reliability-thermal-guard
git pull --ff-only

REM Focused software regressions, no Ollama or external calls
python -m unittest discover -s tests -p "test_v517_b_reliability_thermal.py" -v
python -m unittest discover -s tests -p "test_quality_benchmark*.py" -v
python -m unittest discover -s tests -p "test_ollama_stream.py" -v

REM Full regression; the previous A3 baseline was 1017 tests, 4 Windows skips
python -m unittest discover -s tests -v

REM Bounded read-only sensor diagnostic
python -m scripts.thermal_check --samples 6 --interval 3

REM Optional read-only status in Satou's text CLI
python main.py
/thermal-status
/exit
```

**Do not enable the new guard or run long continuous model loops
until the regression suite passes on Windows.**

## Optional explicit activation (after tests)

In the local untracked `.env` file only, if you choose to
enable it (never commit `.env`):

```dotenv
SATOU_THERMAL_GUARD_ENABLED=true
SATOU_THERMAL_WARN_C=80
SATOU_THERMAL_STOP_C=85
SATOU_THERMAL_RESUME_C=75
```

The `.env.example` remains OFF by default. Running `/thermal-status`
does not enable thermal blocking; it is a report-only tool.

## Regression scope / acceptance checklist

- [ ] New offline tests pass on actual user Windows setup.
- [ ] Full existing suite passes with the usual 4 Windows symlink skips.
- [ ] User confirms `/thermal-status` reads values comparable to `nvidia-smi`.
- [ ] Direct `Ollama.chat` length error never returns a partial answer.
- [ ] Streaming thermal stop does not commit a partial turn.
- [ ] Guard disabled does **not** invoke NVIDIA subprocess.
- [ ] Guard enabled with no sensor fails closed for local direct replies.
- [ ] User-approved short live smoke under temperature monitoring.
- [ ] No unexpected disruption to Piper, speech recognition, research
  permission, knowledge store, cloud opt-ins or tool execution.
- [ ] No merge, production model switch, or dependency installation
  before review.

**A3 model comparisons continue separately.** The evaluation harness,
fixtures, Qwen/Llama model settings, and existing Draft PR #19 were
not modified by this branch. Any source-specific model responses are
public synthetic benchmarks; they are not proof of factual reliability.


---

## Windows validation evidence — user-run, 2026-11-08

The user checked out `feature/v5-17-b-reliability-thermal-guard`
and ran the prescribed commands in Windows CMD. **This section records
actual user-run observations, not GitHub CI or assistant-executed
Windows tests.**

| Gate | Actual result | Decision |
| --- | --- | --- |
| Focused `test_v517_b_reliability_thermal.py` | **26 tests / 26 passed** (0.013s) | PASS |
| `test_quality_benchmark*.py` | **37 tests / 37 passed** (0.280s) | PASS |
| Full `unittest discover -s tests -v` | **1046 tests total: 1042 passed + 4 skipped**, 0 failures/errors, 25.264s | PASS |
| Bounded `thermal_check --samples 6 --interval 3` | 6/6 valid samples; **45,46,46,47,47,47 C**, VRAM **0 MiB**, power **12.1–12.6 W**, all `NORMAL` | PASS (idle sensor) |
| Real model inference with guard ON | **Not performed** in supplied log | PENDING |
| Temperature data concurrent with model inference | **Not included** | PENDING |
| Long-session safety / other standalone model paths | **Not tested** | NOT CLAIMED |

Four full-suite skips concern Windows directory/file symlink permissions;
they are existing environment-dependent skips, **not regressions**.

The focused test intentionally passes an invalid
`--samples 500` value to the monitor to verify that the CLI
**rejects out-of-bounds requests before accessing GPU telemetry**.
Argparse prints `error: Batas: --samples 1-30...` inside the
test output, but the enclosing test is `ok` and the full suite
finishes `OK (skipped=4)`. This is expected negative-test output,
not a runtime failure.

**Current decision:** the offline regression and read-only GPU
sensor gates are satisfied. Keep `SATOU_THERMAL_GUARD_ENABLED=false`
as the default, and proceed only with an explicit **short,
monitored** real-model smoke. Do not infer sustained 24/7
operational safety from 15 seconds of low-load readings.

### Optional, temporary CMD-only live thermal smoke (after passing tests)

Open a second CMD window **before** model inference and keep it
running throughout the smoke:

```bat
nvidia-smi --query-gpu=temperature.gpu,memory.used,power.draw --format=csv -l 2
```

In the repository CMD, set the guard only for this terminal
session (leave the tracked `.env.example` and private `.env`
unchanged), and start the real Satou CLI:

```bat
set SATOU_THERMAL_GUARD_ENABLED=true
python main.py
```

Inside Satou, execute only short, non-sensitive commands:

```text
/thermal-status
Jelaskan apa itu primary key dalam satu kalimat.
/thermal-status
/exit
```

After the program exits, **disable the temporary environment
override** in that CMD session:

```bat
set SATOU_THERMAL_GUARD_ENABLED=
```

Stop the separate `nvidia-smi` monitor with Ctrl+C. Check the
temperature trace, whether `/thermal-status` showed admission
`READY` or `WARM`, and whether the local request completed,
or failed with a justified `ProviderError` /
`ThermalGuardError`. If the model hits the 128-token cap,
**that is an expected fail-closed response rather than a
successful model answer**. Do not increase GPU load just to
make this smoke pass. If temperatures rapidly climb near
the observed NVIDIA 87 C target or the laptop acts oddly,
stop and let it cool.

**Limitations of the smoke:** it exercises the direct
Assistant text path and sensor only. It does not prove
background research paths, embeddings, separate processes,
blocked non-streaming calls, device-wide arbitration,
or all-day continuous AI workload safety. No merge, default
activation, automatic model install or permanent settings
change is authorized by the successful unit tests.


---

## Live runtime observation: PowerShell smoke with guard OFF — 2026-11-08

User ran a real local Qwen3.5:2B Satou text conversation under
**Windows PowerShell**, after successfully pulling PR #20's
documentation updates. The user entered:

```powershell
set SATOU_THERMAL_GUARD_ENABLED=true
python main.py
```

**This is CMD environment-variable syntax, NOT PowerShell syntax.**
PowerShell's `set` is an alias for `Set-Variable`; it did
not place `SATOU_THERMAL_GUARD_ENABLED` into the process
environment inherited by Python. Satou correctly reported:

```text
[Satou] Thermal admission: OFF (default).
```

The single real local request **succeeded with the guard OFF**:
- Qwen3.5:2B: **load 0.66 s**, prompt **0.37 s**,
  generation **0.71 s**, **24 output tokens**.
- Before inference, `/thermal-status` showed
  **46 C, 63 MiB GPU memory, 3.8 W**.
- Immediately after, the status command showed
  **62 C, 3290 MiB, 35.5 W**.
- A separate two-second `nvidia-smi` sampler observed
  a **60 C** high sample, roughly **46-51 C** while
  settling, and reported 3290 MiB peak device GPU
  memory. A lower sampled peak in one terminal vs
  the status command is compatible with different
  sample times; neither is a sustained thermal maximum.
  Retained GPU memory after the reply is consistent
  with Ollama `keep_alive`, not evidence of active
  GPU computation. No device-only allocation attribution
  or all-day thermal-safety claim is made.
- **The guard's live-enabled behavior is NOT verified**;
  this was a valid unguarded short local inference smoke.

### Correct temporary PowerShell activation (user opt-in only)

In **PowerShell**, not CMD, set an environment variable
for the current terminal and explicitly verify it:

```powershell
git pull --ff-only
$env:SATOU_THERMAL_GUARD_ENABLED = "true"
python -c "import os; print('Thermal guard env:', os.getenv('SATOU_THERMAL_GUARD_ENABLED'))"
python main.py
```

Inside Satou:

```text
/thermal-status
Jelaskan apa itu primary key dalam satu kalimat.
/thermal-status
/exit
```

Expected **only when the guard is really enabled**:
`Thermal admission: READY; READY.` or
`Thermal admission: WARM; READY.`; a hot GPU instead
reports `HOT` / `COOLING` / `BLOCKED`, and an
unreadable sensor reports `SENSOR_UNAVAILABLE` /
`BLOCKED`. If it still reports `OFF (default)`,
**stop the smoke and inspect the environment first**.
Do not infer a successful thermal admission from a
normal Ollama answer alone.

After `/exit`, remove the temporary PowerShell
environment variable:

```powershell
Remove-Item Env:SATOU_THERMAL_GUARD_ENABLED -ErrorAction SilentlyContinue
```

In **CMD** (not PowerShell), the equivalent setup and
cleanup are:

```bat
set SATOU_THERMAL_GUARD_ENABLED=true
python main.py
set SATOU_THERMAL_GUARD_ENABLED=
```

Keep a **second terminal** running
`nvidia-smi --query-gpu=temperature.gpu,memory.used,power.draw --format=csv -l 2`
during the short model request. Do not perform prolonged
thermal stress just to prove guard operation; automated
tests cover the hot/blocked path with mocked sensor
readings. Keep `.env.example` unchanged and the new
guard **OFF by default** until live verification and
explicit user acceptance.

**Next gate:** repeat this one short request with the
PowerShell environment correct, confirm the
`/thermal-status` label is **READY/WARM** (not OFF)
and share the concurrent temperature monitor. No
code fault was demonstrated by the accidental `set`
syntax mistake, so this checkpoint is documentation
only.


---

## B3 verified guarded live smoke — CMD inference + PowerShell monitor, 2026-11-08

The user corrected the earlier shell mismatch by using **Windows CMD**
for the application and `set SATOU_THERMAL_GUARD_ENABLED=true`,
while a second **PowerShell** terminal independently sampled NVIDIA
GPU temperature/memory/power every two seconds. Both terminal
logs were supplied together, and the variable was cleared in CMD
after `/exit` with `set SATOU_THERMAL_GUARD_ENABLED=`.

**Real (not mocked) one-turn Qwen3.5:2B smoke:**

| Observed metric | Before request | After request |
| --- | --- | --- |
| Satou `/thermal-status` | `Thermal admission: READY; READY.` | `Thermal admission: READY; READY.` |
| Snapshot GPU temp | **46 C** | **53 C** |
| Snapshot GPU used memory | **2558 MiB** | **3290 MiB** |
| Snapshot GPU power | **4.2 W** | **25.4 W** |

The assistant returned a valid one-sentence description of
SQL primary keys, and Ollama profile reported
`load=0.28s`, `prompt=0.05s`, `generate=1.08s`,
`output=38 tokens`. No `ProviderError` or
`ThermalGuardError` appeared. The guard remained
`READY` both before and after the real model call,
and a successfully guarded local reply was produced.

**Independent PowerShell trace:** the visible monitor's
maximum sampled temperature was **53 C** and sampled
memory peak was **3290 MiB**; GPU temperature dropped
back to **44–45 C** after the short activity. The
loaded-memory trace decreased to **2558 MiB** while
power was near **4 W**, consistent with memory residency
at low computation, though it does not identify which
process owned allocations. Sampled readings are not
guaranteed absolute instantaneous peaks.

**Updated acceptance:**
- [x] Windows offline focused + full regressions (26 / 37 / 1046)
- [x] Six idle diagnostic sensor samples, 45–47 C
- [x] Real local Qwen **text** inference with guard
  explicitly ON through CMD environment variable
- [x] Independent concurrent NVIDIA load-temperature samples
  during this one short guarded text request
- [ ] Guard-enabled real voice streaming / preload
  smoke under normal load
- [ ] Sustained multi-task behavior, broader Ollama
  provider paths, and system-wide arbitration
- [ ] Full v5.17-D model lifetime / keep-alive policy

**Interpretation:** This is the first positive *live
guarded text* smoke, not proof that an actual hot
GPU request was physically blocked. The hot threshold
(85 C), cooldown latch (75 C), sensor unavailable
denial, cooperative mid-stream stop and concurrent
admission behavior remain **mock-tested**, not
demonstrated at elevated real hardware temperatures.
Do NOT intentionally heat the GPU to test them.
The protection is still **opt-in and OFF by default**.
Neither this live smoke nor passing unit tests is a
24/7 hardware-safety guarantee. PR #20 remains Draft,
unmerged, and stacked on A3 PR #19. No tested
runtime code was modified after this smoke; only
documentation and PR checklist were updated.
