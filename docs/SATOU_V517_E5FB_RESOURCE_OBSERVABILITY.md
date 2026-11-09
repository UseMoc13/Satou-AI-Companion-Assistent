# Satou v5.17-E5f-b — On-demand Resource Observability (Draft)

**2026-11-09 | Manual only | Read-only | No hidden model calls**

## Why this is the next gate

E5f-a passed the owner's Windows regression (**12/12 focused,
1,590 full tests OK, 6 symlink skips**). One Qwen2B Piper
priming OFF/ON comparison showed first-playback callbacks of
**2.31 vs 2.29 seconds**, with different response lengths.
That does **not** justify enabling priming, nor selecting Qwen4B
as the universally fastest model.

Before changing the Satou single-primary strategy, we need
a *grounded* view of which Ollama models are resident and
whether device-wide memory pressure changes before and after
a real user-controlled voice turn.

Existing `/residency-status` already provides **one** read-only
snapshot. E5f-b adds an independent **bounded manual CLI script**
for repeating a few measurements. It reuses existing D2's
strict local `/api/ps` client and B's read-only `nvidia-smi`
sensor; it does not introduce another Ollama API client.

## What is (and is not) measured

- **System RAM available/total** from already installed optional
  `psutil`. If unavailable, report unknown; never install packages.
- **NVIDIA GPU memory used, temperature, power** from the existing
  fixed-argv `nvidia-smi` sensor. The existing sensor chooses the
  *hottest* GPU on multi-GPU devices. Its memory reading refers
  to the selected device **across all applications**, not
  Satou or the current model.
- **Ollama active model count + sum of `size_vram`** as reported
  by `GET http://127.0.0.1:<port>/api/ps` (also accepts
  `localhost`). The sum is **not** equivalent to total used GPU
  memory, and cannot prove which process owns an allocation.
- Each of up to five observations is independent. No process
  attribution, PCIe transfer, audio-onset measurement, GPU
  allocation or automatic performance ranking is attempted.

A zero from a successfully empty Ollama snapshot means Ollama
reported **zero** active models; an unavailable probe is labelled
*sensor tidak tersedia* or *Ollama tidak tersedia*, **never zero**.

## Privacy and safety contract

- Dry-run **default**; no local API read, GPU sensor, model call or
  file write unless the user explicitly passes `--run`.
- `--run` performs at most **5** samples, with **0.5–5s** intervals,
  synchronously in the foreground. No scheduler or background worker.
- The Ollama URL must be the existing loopback **HTTP** endpoint;
  remote hosts, HTTPS redirects, URL credentials and paths are refused
  through the existing `ResidencyMonitor` validation.
- Read-only `GET /api/ps`; no `pull`, `stop`, inference,
  warmup, unload, cloud, new prompt, screen, microphone or TTS calls.
- Only bounded resource numbers are printed, no messages,
  transcripts, API keys, source content, raw server JSON or files.
- Failure of each sensor is shown as unknown, not interpreted as
  a model unloaded or a GPU-safe state.
- This adds **no `.env` switch**: deliberate `--run` is the
  explicit consent gate. Existing `SATOU_OLLAMA_URL` configuration
  must already resolve to HTTP localhost.

## Windows acceptance — offline mocked tests first

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5fb-resource-observability
python -m unittest discover -s tests -p "test_v517_e5fb_resource_probe.py" -v
python -m unittest discover -s tests -v
```

**12 new offline tests** check default dry-run, bad arguments,
remote host rejection before any sensor access, sample limits,
zero vs unavailable semantics, sanitized failures, preinstalled
RAM sensor, no hidden sleep, and mocked read-only resource probes.

If tests pass, first inspect the dry-run help:

```powershell
python -m scripts.e5fb_resource_probe
```

It must print `DRY-RUN` without contacting Ollama or NVIDIA.
Only if desired, collect **on demand** while Satou is idle:

```powershell
python -m scripts.e5fb_resource_probe --run --samples 3 --interval 1
ollama ps
```

The returned resource numbers are **not** saved automatically.
For a manual comparison, perform a normally authorized Satou
voice turn and rerun the same resource probe afterwards.
Keep the laptop workload reasonably similar; GPU games, browser
rendering, Windows compositor and other processes can cause
changes unrelated to Satou. Do not post paths, keys, logs with
private text or output from unrelated user applications.

The probe can run whether Satou is already running or not;
it has no integration with Satou request boundaries, so it does
**not** measure exact per-request peak VRAM. Further E5f-c
profiling should only be proposed after real Windows data.
For existing voice startup numbers, continue using
`SATOU_PROFILE=true`; do not conflate them with this probe.

## Owner Windows validation — 2026-11-09

After fetching and switching to
`feature/v5-17-e5fb-resource-observability`, the owner reported:

- `test_v517_e5fb_resource_probe.py`: **12/12 OK** in **0.025s**.
- Whole repository: **1,602 tests OK (6 Windows symlink skips)** in **23.585s**, **zero failures**.
- `python -m scripts.e5fb_resource_probe`: correctly printed
  `DRY-RUN`, 3 planned samples at 1-second intervals and no
  actual resource readings.
- During invalid-argument tests `argparse` printed expected
  usage/error output; each test still ended `ok`.

**Code, mocked safety gates and dry-run have passed.**
**Real --run resource snapshots remain pending.** Do not claim
verified GPU/RAM occupancy, first-audio speedup, or VRAM
availability. Keep the E5f-c resource-admission decision gated
until grounded owner measurements are available.

## First owner REAL idle snapshot — 2026-11-09

The owner explicitly ran `--run --samples 3 --interval 1` in an
idle Windows environment. This is the first non-mocked
resource-probe observation; it is **not** a live Satou inference.

| Signal | Sample 1 | Sample 2 | Sample 3 |
|---|---:|---:|---:|
| Available system RAM (MiB) | 17025 | 17041 | 17016 |
| Total RAM (MiB) | 32472 | 32472 | 32472 |
| NVIDIA sensor `memory.used` (MiB) | 0 | 0 | 0 |
| NVIDIA temperature (°C) | 41 | 41 | 41 |
| NVIDIA power (W) | 3.9 | 3.8 | 3.8 |
| Ollama active model count | 0 | 0 | 0 |
| Ollama reported sum `size_vram` (MiB) | 0 | 0 | 0 |

A separately executed `ollama ps` returned the header but no
model rows, consistent with `GET /api/ps` reporting zero loaded
Ollama models. The probe finished read-only without creating logs
or causing model loading/unloading.

**Interpretation:** This establishes an **idle baseline** only:
RAM availability around 17,000 MiB, one NVIDIA sensor at 41°C
with a reported memory-used field of 0 MiB, and no Ollama
models resident at that moment. It cannot demonstrate that Qwen
2B or 4B fits entirely in GPU VRAM, show peak during generation,
or prove which process owns a future memory allocation. Sensor
zero is a *reported reading*, not a verified guarantee of
zero physical allocation.

### Next grounded active-model sample (manual, user initiated)

Use **two separate PowerShell terminals**. In terminal A, with
the installed model explicitly selected, start an ordinary
authorized Satou voice session. Single-primary E5e-b and
interactive profile are independent opt-ins and must be set
in that terminal if desired:

```powershell
$env:SATOU_SINGLE_PRIMARY_ENABLED="true"
$env:SATOU_E5_MULTIMODEL_ENABLED="false"
$env:SATOU_RESOURCE_PROFILE="interactive"
$env:SATOU_PIPER_PRIME_ENABLED="false"
$env:SATOU_MODEL_CHAT="qwen3.5:4b-q4_K_M"
python main.py --voice
```

Wait until voice warmup completes and Satou is in a normal
ready/listening state. In **terminal B**, while terminal A
still runs and the model may be resident, **first change into the
repository root**. A new PowerShell session can start from the user
home directory; `python -m scripts.e5fb_resource_probe` requires the
repo's `scripts` package to be importable from that working folder.
Running it from the home folder yields
`No module named scripts.e5fb_resource_probe`; this is a
**working-directory error, not a missing Python dependency**.

```powershell
Set-Location "$HOME\Desktop\Satou-AI-Companion-Assistent"
Test-Path .\scripts\e5fb_resource_probe.py
# Expect True, then explicitly request local read-only measurements:
python -m scripts.e5fb_resource_probe --run --samples 5 --interval 1
ollama ps
```

If your checkout is elsewhere, use its actual repository root.
Do not change `PYTHONPATH`, reinstall Python or call the script by
absolute file path to bypass module import assumptions.

Optionally perform a short **user-initiated** voice turn and
repeat the read-only probe while the model is still present.
Do **not** require a private utterance, unsolicited speech,
or any network/cloud request. Keep sample runs within the
existing 5-sample limit. An after-the-fact snapshot alone
can miss allocations or loaded models if `keep_alive` has
expired (the interactive CHAT request policy uses 120s).
The manual sensor samples still cannot establish *peak*
VRAM during inference; use them to compare verified idle
vs resident states only. Model `qwen3.5:2b` can be compared
in a separate deliberate session, not switched automatically.

**E5f-b status:** unit and full regression passed; default
dry-run and the real idle sample have now passed. The
**active-model sample and attribution limitations remain
open**. Do not turn this baseline into an automatic
resource-admission or model residency decision.

## Active-model observation, probe still pending — owner Windows 2026-11-09

During the owner's attempted two-terminal E5f-b experiment:
- **Terminal B** started at the Windows user home folder and
  `python -m scripts.e5fb_resource_probe` failed with
  `No module named scripts.e5fb_resource_probe`. The script
  exists in the repository; it was invoked from the wrong
  current working directory. The instructions above now require
  explicit `Set-Location` in terminal B.
- A separate `ollama ps` from terminal B **succeeded** and
  showed `qwen3.5:4b-q4_K_M`, `SIZE 3.7 GB`,
  `PROCESSOR 52%/48% CPU/GPU`, context `4096` and
  approximately one minute of remaining model residency.
  This is **Ollama model placement**, not CPU/GPU utilization
  percentages, and the SIZE field is not observed VRAM usage.
- Terminal A started Satou voice with single-primary ON, E5a OFF,
  interactive profile and Piper priming OFF. It reported
  `Ollama preload 17.03s; load_duration=0.00s`,
  Whisper preload 0.84s, Piper preload 0.94s and
  `Siap menerima input F9`. Voice mode then exited
  without an utterance; no inference/first audio latency measured.
- A preexisting `RequestsDependencyWarning` appeared, but
  did not prevent voice startup; do not blindly upgrade packages
  or claim it caused the warmup cost.
- Because terminal B's actual `--run` **failed before probing**,
  there are **no loaded-model NVIDIA/RAM sensor measurements** yet.
  We therefore cannot calculate Qwen4B VRAM utilization or
  declare a safe admission threshold. The earlier idle baseline
  remains valid, and this `ollama ps` adds only model-residency
  evidence.

**Next step:** rerun the explicit `--run` probe from the repo
root while the model is resident; the interactive chat TTL may
expire, requiring a new manually initiated voice session.
This is documentation-only, not a code or installation bug.

## Successful Qwen4B resident-state measurements — 2026-11-09

The owner corrected Terminal B's working directory; 
`Test-Path .\\scripts\\e5fb_resource_probe.py` returned
`True`. The user then explicitly executed the read-only probe with
`--run --samples 5 --interval 1` while Qwen4B was resident:

| Signal | Sample 1 | Sample 2 | Sample 3 | Sample 4 | Sample 5 |
|---|---:|---:|---:|---:|---:|
| Available RAM (MiB) | 14852 | 14866 | 14868 | 14852 | 14712 |
| Total system RAM (MiB) | 32472 | 32472 | 32472 | 32472 | 32472 |
| NVIDIA memory.used (MiB) | 2443 | 2443 | 2443 | 2443 | 2443 |
| GPU temperature (°C) | 41 | 42 | 41 | 41 | 41 |
| GPU power (W) | 4.1 | 4.2 | 4.2 | 4.1 | 4.1 |
| Ollama models in `/api/ps` | 1 | 1 | 1 | 1 | 1 |
| Ollama sum `size_vram` (MiB) | 1715 | 1715 | 1715 | 1715 | 1715 |

A separate `ollama ps` confirmed
`qwen3.5:4b-q4_K_M` (SIZE **3.7 GB**), context **4096**,
**52% CPU / 48% GPU model placement** and around **11 seconds**
remaining at observation time. The percentages are *model
placement*, NOT current CPU or GPU utilization; 3.7 GB refers
to the Ollama size field, not 3.7 GB exclusively in VRAM.

Comparing different idle/resident sessions:
- **Idle**: mean available RAM **17,027 MiB**, NVIDIA
  memory.used **0 MiB reported**, Ollama **0 active**.
- **Loaded Qwen4B**: mean available RAM **14,830 MiB**, NVIDIA
  memory.used **2,443 MiB**, Ollama `size_vram` **1,715 MiB**.
- Available RAM differed by ~**2,197 MiB** between sessions.
  This is a system observation, **not** an isolated measurement
  of Qwen's physical RAM usage; Windows caching/background
  processes and other workloads may change.
- The difference between device-wide NVIDIA memory.used and
  Ollama's size_vram is **728 MiB**. Do **not** attribute it
  wholly to Ollama runtime or unrelated apps; sensors report
  different scopes/definitions.
- The observed 41–42°C / 4.1–4.2W indicates a **resident, mostly
  idle GPU state**, not loaded inference, peak temperature or
  maximum VRAM requirement. The samples occurred close together
  and are not five independent load scenarios.

**E5f-b read-only resource measurement gate is now satisfied for
idle and Qwen4B-resident states.** The actual device-wide GPU
memory during generation, CPU/RAM consumption *per process*,
and real response quality/TTFA remain unmeasured. A single
resident-state baseline is not a sound threshold for automatic
model admission, forced unload, or keeping multiple chat LLMs
warm. Favor single-primary chat + explicit specialist use and
keep `SATOU_PIPER_PRIME_ENABLED=false` until better evidence.

### E5f-c engineering decision

**Do not implement active resource eviction/admission yet.**
Before setting VRAM thresholds or any automatic LLM switching,
collect one more deliberately user-triggered snapshot while
actually generating a response (or a separate Qwen2B run).
It is optional for E5f-b acceptance but needed for E5f-c
threshold claims. The earlier E5f-a voice loop can be used
without additional installs or exposing private utterances.
No default `.env` change is justified by this snapshot alone.

## Owner three-phase voice resource series — 2026-11-09

The owner captured **three manually identified activity phases**,
each comprising 5 snapshots (1s requested spacing), while the
installed `qwen3.5:4b-q4_K_M` was in Ollama residency. The user's
labels are "preparing voice", "after asking" and "model answering
with voice"; the resource probe is NOT synchronized to Ollama
request boundaries or actual audio output. These are *short
sampling windows*, not continuous peak monitoring.

| Signal | Voice preparation | After question | Voice answer/playback |
|---|---:|---:|---:|
| Available RAM mean (MiB) | 14,749.8 | 14,431.0 | 14,398.2 |
| Available RAM range (MiB) | 14,540–14,891 | 14,359–14,523 | 14,388–14,404 |
| NVIDIA memory.used (MiB) | 2,443 | 2,447 | 2,447 |
| GPU power mean (W) | 8.84 | 16.78 | 4.32 |
| GPU power max sampled (W) | 14.5 | **37.0** | 4.4 |
| GPU temp max sampled (°C) | 46 | **56** | 43 |
| Ollama active models | 1 | 1 | 1 |
| Ollama sum `size_vram` (MiB) | 1,715 | 1,715 | 1,715 |

All 15 read-only requests succeeded. Each phase's associated
`ollama ps` confirmed only Qwen3.5 4B at **SIZE 3.7 GB**,
**52% CPU/48% GPU model placement**, context **4096**, with
roughly one minute of remaining residency. This placement is not
real-time utilization, and GPU memory.used covers **all** apps.
The Ollama model size_vram report remained 1,715 MiB across
all phases, while device-wide NVIDIA used memory rose only
4 MiB from preparation to later windows. Sensor definitions
differ; do not infer actual per-process VRAM or that the
model's GPU memory requirement peaks at 2,447 MiB.

The power/temperature elevation in the user's "after asking"
phase (sampled peak **37W, 56°C**) is **consistent** with
GPU computation but cannot be attributed to a particular
model operation or proven to be thermal peak. GPU power during
voice-answer samples was 4.3–4.4W, consistent with an idle-like
GPU while CPU Piper / audio playback may continue. Because
these windows aren't synchronized with the LLM stream, the
data do not establish per-request peak VRAM.

### The same run's actual voice log

With single-primary ON, E5a OFF, D3 interactive, Piper priming
OFF, Qwen4B:
- Ollama voice warmup wall **8.63s** (`load_duration=0.00s` as
  separately reported by its diagnostic); Whisper preload
  **0.69s**, Piper preload **0.88s**.
- Microphone STT **0.78s** with nonzero transcription noise
  (initial word transcribed `Apapah` rather than `Apa`).
- First Ollama token **2.03s**. WAV/player-dispatch signal
  **5.30s** (NOT audible), full LLM generation finished
  **5.48s**, **50 tokens**.
- The first post-`music.play()` callback was at **6.80s**
  (still NOT an acoustic hearing timestamp).
- Piper chunk 1 synth **1.90s**, subsequent chunk synth
  **0.18s / 0.10s**.
- Playback durations **8.94s / 4.27s / 2.19s**
  (sum **15.40s**), total live response plus TTS **22.02s**;
  3/3 chunks played.
- The topical response included an oversimplified/inaccurate
  technical explanation of Java bytecode/runtime compilation;
  this is an **answer-quality** issue independent of resource
  occupancy. Any opt-in NRO progress feedback must NOT
  pre-empt the answer, contradict it, or invent facts.

**Engineering interpretation:** No observed severe GPU
thermal signal or escalating allocation in these short
samples. Keep one primary LLM and manual specialists; defer
automatic admission/eviction thresholds. Improving perceived
voice responsiveness calls for separately measured
sentence segmentation, Piper first-chunk synthesis, audio
device startup and full spoken playback duration. Do not
confuse **first token**, **WAV dispatch**, **playback-start
callback** and **audible onset** (not measured). In particular,
do not play an unnecessary spoken acknowledgement over Piper
when the answer is already queued.

**E5f-c evaluation-only outcome:** preliminary GPU/resource
observability is sufficient to DEFER implementing automatic
admission; a true continuous peak trace and a matched
controlled second run are still needed to make positive
VRAM-safety claims. Next implementation priority should be
the opt-in latency-safe E5g voice coordinator (quiet visual
feedback by default) or playback-pipeline profiling,
not hidden autonomous model switching.

## Acceptance checklist

- [x] 12 focused E5f-b tests pass on Windows
- [x] Full suite regression passes
- [x] Default dry-run produces intended no-sampling behavior (mocked tests plus manual dry-run)
- [x] Explicit read-only --run yields grounded **idle** resource snapshots
- [ ] Unknown sensor never displayed as zero or safety guarantee
- [x] Repeated manual snapshot captured Qwen4B resident state (5 samples); peak during inference remains unknown
- [ ] No auto model routing, stop/pull, cloud, file writes or speech
- [ ] PR remains Draft; no merge to develop without owner approval

This stage is *observability only*, not an automatic Resource
Admission Controller, model sleep implementation or audible TTFA
measurement.
