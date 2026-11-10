# Satou v5.17 — Replanned Roadmap: Resource-Efficient Companion

**Decision date: 2026-11-09.** Supersedes the previous proposal to
immediately enable latency-driven multi-LLM switching.

## Why the plan changed

The user's Windows RTX 3050 (4GB VRAM) + 32GB RAM machine is capable
of running local AI but may not efficiently keep two larger chat models
resident simultaneously. The E5d first controlled run (rounds=2,
keep_alive=15s) gave Qwen4B load values **7.69, 0.90s** in grouped
requests versus **8.84, 8.84s** in alternating requests. Llama3B
grouped load was **5.98, 0.57s**, while alternating load was
**0.64, 6.01s**. Single-run medians are *descriptive only*: cache
state, output token differences, block order, CPU/GPU split, and
thermals are uncontrolled. A reverse-order experiment is optional
before making any performance-policy claim.

The key user-experience objective is **not** to force multiple chat
models to stay resident. Satou should feel like one reliable local
companion. Small specialists (STT/Piper/validated tools/RAG) can be
called as needed; alternate LLMs remain explicitly available but should
not be switched reflexively for every lightweight request.

The user also proposed both responsive early feedback during slow model
loads and occasional companion random events. The risks are repetitive
template chatter, unsolicited speech during focused work, voice
collisions, inaccurate partial answers, competing GPU/CPU loads, and
confusing emotional engagement with task completion.

## Updated architecture

```text
User (text/voice) ----> Satou interaction coordinator
                         |      (TaskFrames, permissions, DND)
                         |
                         +-- Local PRIMARY chat LLM (target Qwen3.5 4B)
                         |      +-- existing stream -> chunked Piper
                         |      +-- separate slow-load/first-token metrics
                         |
                         +-- On-demand specialists:
                         |      faster-whisper / Piper / deterministic tools
                         |      Retrieval / Vision (explicit permission)
                         |      optional alternate LLM or cloud (explicit)
                         |
                         +-- NRO latency feedback lane (context-sensitive)
                         |      default silent; no speculative facts
                         |      cancels when model begins, user interrupts,
                         |      or a tool/voice turn is active
                         |
                         +-- NRO proactive event lane (strictly lower priority)
                                ambient avatar events first
                                spoken events only if separately opted in
                                no live camera/screen sensing without consent
```

Interaction priority: **reactive user request > main answer/stream >
optional latency feedback > optional ambient visual > optional
conversational proactive event**. No second LLM is permitted solely to
generate filler while a larger LLM loads.

## Stages and acceptance gates

| Stage | Scope | Gate |
|---|---|---|
| E5a/b/c | Completed handoff, guided failures, numeric Ollama timing | Windows validated, Draft |
| E5d | 8/12-call grouped vs alternating benchmark | 16 focused + 1534 full tests OK; first 8/8 live; reverse order optional |
| E5e-a | NRO safe config, pure policy, DND, explicit read-only CLI simulation, no scheduler/audio | Windows **23/23 focused; 1,557 full tests OK (6 skipped)**; policy accepted, real events pending |
| **E5e-b (CURRENT)** | Opt-in single-primary auto-routing, voice warmup/model/TTL consistency, manual overrides preserved | **Windows 21/21 focused + 1,578 full tests OK (6 skipped)**, CLI smoke accepted; measured voice/quality A/B pending |
| E5f-a | First-audio WAV dispatch vs playback-start callback, optional silent CPU Piper priming (default OFF) | **Windows 12/12 focused, 1,590 regression OK (6 skipped)**; real priming speedup not established |
| E5f-b | Manual bounded read-only snapshots: RAM, NVIDIA GPU memory (all processes), Ollama resident models | **Windows 12/12 focused, 1,602 regression OK (6 skipped)**; idle and Qwen4B resident read-only snapshots accepted (GPU 2,443 MiB total used, Ollama VRAM 1,715 MiB, mean RAM available 14,830 MiB) |
| E5f-c (EVALUATION) | 15 Qwen4B voice-phase resource snapshots, decision whether automatic admission is justified | GPU used 2,443–2,447 MiB across sampled phases; sampled max 37W/56°C; **defer automatic admission/eviction**, peaks still unproven |
| E5g-a | Opt-in quiet terminal progress once per delayed voice turn; first-token/ESC/playback/done gates, no new worker or TTS | **Owner Windows 20/20 focused + 1,622 full tests OK (6 skipped)**; visual progress and ESC voice smoke passed, no speed claim |
| E5g-b | Improve Piper speaking pace using existing 0.90 length_scale and optional local English phrase voice | **Owner Windows 14/14 focused + 1,636 total tests OK (6 skipped)**; real voice 0.80–0.90 comfortable; separate English ONNX still unverified |
| E5g-c | Later: expressive speech speed in 0.80–0.90 band, context-aware slash/markup normalization and multilingual TTS comparison | No global text rewrite, no random voice events, no first-audio latency optimization without owner demand |
| E5g-d0 | Local F7 **typed correction** during existing STT confirmation plus optional `review_all` for high-confidence mistakes | **Owner Windows 23/23 focused + 1,659 total tests OK (6 skipped)**; real F7 and ESC voice smoke passed |
| E5g-d1 | Optional **terminal answer text when ESC interrupts Piper**, full-vs-partial model-generation distinction | **Owner Windows voice smoke: complete/partial text visible on ESC; 15/15 focused tests OK.** Full-suite final summary not in supplied log; keep Draft |
| E5g-d2 | Opt-in **curated contextual Whisper initial_prompt** and **selective exact-pattern ambiguity confirmation** | **Owner Windows 30/30 focused + 1,704 total OK (6 skipped)**; real STT trials still mishear names, accuracy gain not proven |
| E5g-d2b | Repeated F7 correction with terminal-focus reminder and event-loop input polling | **Owner Windows 9/9 new + 23/23 existing F7; full 1,713 OK (6 skipped)**; real repeated F7 works, cause of some ESC cancels unverified |
| **E5g-d3 (CURRENT)** | Opt-in **named-entity near-miss review** and explicit **same-audio multi-prompt Whisper benchmark** | 24 new offline tests awaiting owner Windows; no extra STT in normal voice, no model downloads or automatic saved audio/lexicon |

| E5g-e | Verified personal speech lexicon (opt-in SQLite, separately approved save and delete) | Never persist speculative STT aliases or corrections without an explicit second approval |
| E5h | **Ambient visual events** if a real avatar layer exists; idle-only event scheduler | No extra model, no unsolicited voice, DND/cooldown, explicit idle/focus signal |
| E5i | Separately opt-in **spoken random companion events** with adaptive frequency | Hard mute, ESC/voice interrupt, no event while work/loading, no repeated prompting |
| E5j | On-demand vision / tool specialists; evaluate backend or LoRA alternatives | Permission isolation, no memory leakage or GPU stability regressions |
| E5k | Reassess overall multi-model economics | Paired realistic workloads + answer quality + RAM/VRAM + user UX |

Do **not** mark later stages implemented just because their
configuration options or policy functions exist.

## E5e-b single-primary implementation (Draft, Windows pending)

The baseline normal-chat router is already conservative, but the
E5a/D1 allowlisted low-stakes route could still automatically choose
FAST. E5e-b adds `SATOU_SINGLE_PRIMARY_ENABLED=false` by default;
when turned on, **every automatic direct chat or voice stream** uses
the configured or E5a-pinned CHAT model. Manual `!fast` and manual
`/model-pin fast` remain possible. All cloud permission checks and
TaskFrame continuity remain unchanged.

An important resource fix: voice warmup previously always preloaded
`SATOU_MODEL_CHAT` even if E5a actually routed Qwen4B while the
owner's `.env` still specified Qwen2B. In E5e-b opt-in mode,
preload resolves the *effective CHAT model* from the router and
uses the same D3/D2/legacy keep_alive as direct CHAT. If
E5a+single-primary are both on, startup now requires
`SATOU_MODEL_CHAT=qwen3.5:4b-q4_K_M` to avoid inadvertently
loading a different model for web chat. The check occurs **before**
Ollama/Gemini/SQLite client construction.

Recommended low-switching initial setup: E5a OFF,
`SATOU_SINGLE_PRIMARY_ENABLED=true`,
`SATOU_RESOURCE_PROFILE=interactive`, and an explicitly installed
primary model via `SATOU_MODEL_CHAT`. Exact names must be checked
with `ollama list`; no automatic pulls. Model research/extraction,
embedding and separately invoked tools still have independent model
choices and may require loading. This is **not** a global guarantee
of single-model GPU residency.

See `docs/SATOU_V517_E5EB_SINGLE_PRIMARY.md` for commands,
quality/voice A/B protocols, rollback and safety boundaries.
Do not enable adaptive routing or NRO audio based only on
E5d's single 8-call grouped-first sample.

## E5e-a actual implementation

New pure module `satou/core/nro_policy.py` and settings:
- `SATOU_NRO_LATENCY_MODE=off|silent|adaptive|companion` (default off)
- `SATOU_NRO_FEEDBACK_AFTER_MS=3000` (2000-8000)
- `SATOU_NRO_VOICE_FEEDBACK=false` (independent opt-in)
- `SATOU_NRO_EVENT_MODE=off|ambient|balanced|playful` (default off)
- `SATOU_NRO_PROACTIVE_VOICE=false` (independent opt-in)
- `SATOU_NRO_EVENT_COOLDOWN_MIN=20` (10-60)
- `SATOU_NRO_DO_NOT_DISTURB=true` (default enabled)

Policy rules:
- Even in companion mode, a **focused-work** loading preview is
  visual-only. A voice-ack plan requires casual activity, elapsed
  threshold, explicit voice permission and DND disabled.
- First main-stream token, cancellation or detected user speech
  preempts the preview. No preparatory line is actually spoken yet.
- A proactive event requires explicit activity `idle`,
  `idle_ms>=60000`, a user-presence signal and no active request
  or user speech. Unknown activity is denied rather than guessed.
- A visual event is preferred where available; a spoken-event plan
  additionally requires opt-in, non-ambient event mode and a separate
  probability gate. The plan contains **only kind/reason/channel**,
  not transcript, emotion detection, random text or action requests.
- All events are suppressed by DND. A future actual delivery callback
  can record a monotonic cooldown in RAM; preview never does.
- Zero new threads, timers, random draws, providers, Piper plays,
  model switches, automatic actions, camera/screen reads, or files.
  **No real event is emitted in E5e-a.**
- Strict validated modes, bounds and boolean types; invalid opt-in
  configuration fails rather than silently enabling anything.

Read-only manual diagnostic commands in **text CLI**:
```text
/nro-status
/nro-preview loading-work
/nro-preview loading-casual
/nro-preview loading-interrupted
/nro-preview event-idle
/nro-preview event-busy
```
All `/nro-preview` values are **fixed simulated** conditions, not
observations of the user's actual activity. The `/reset` command
clears only the NRO delivery timestamp, not other data or settings.

### Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5e-nro-safety-foundation
python -m unittest discover -s tests -p "test_v517_e5e_nro_policy.py" -v
python -m unittest discover -s tests -v
```

Only after tests pass, test two no-action settings in the current
PowerShell session (no need to edit private `.env`):

```powershell
$env:SATOU_NRO_LATENCY_MODE = "silent"
$env:SATOU_NRO_EVENT_MODE = "ambient"
$env:SATOU_NRO_DO_NOT_DISTURB = "true"
$env:SATOU_NRO_VOICE_FEEDBACK = "false"
$env:SATOU_NRO_PROACTIVE_VOICE = "false"
python main.py
```

Inside text CLI:
```text
/nro-status
/nro-preview loading-work
/nro-preview loading-casual
/nro-preview event-idle
/nro-preview event-busy
/reset
/exit
```

Observe NRO says policy/preview only; no sound or event appears.
Cleanup the temporary environment variables (to avoid affecting
another experiment):

```powershell
Remove-Item Env:SATOU_NRO_LATENCY_MODE -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_NRO_EVENT_MODE -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_NRO_DO_NOT_DISTURB -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_NRO_VOICE_FEEDBACK -ErrorAction SilentlyContinue
Remove-Item Env:SATOU_NRO_PROACTIVE_VOICE -ErrorAction SilentlyContinue
```

### Shared .env review checklist

User may share `.env` only after redacting **all API keys, passwords,
tokens, session IDs, absolute personal paths, private URLs, hostnames,
e-mail addresses and any personal facts**. It is preferable to replace
values with `<REDACTED>` but retain variable names, bools and general
numeric settings. Reviewing does not require the actual secret.
The assistant should check conflicts between E5a/D1/D2/D3 flags,
voice warmup vs keep_alive, model tags and residency policy, and
all new NRO opt-ins. Never copy secrets into a GitHub PR.

## Windows acceptance observed — 2026-11-09

The user confirmed E5e-a in a Windows shell without changing the private `.env`:

- `test_v517_e5e_nro_policy.py`: **23/23 PASS** (0.023s).
- Whole repository suite: **1,557 tests OK (6 Windows symlink skips)**, 38.359s.
- Text CLI launched with temporary, explicit PowerShell variables:
  `SATOU_NRO_LATENCY_MODE=silent`, `SATOU_NRO_EVENT_MODE=ambient`,
  `SATOU_NRO_DO_NOT_DISTURB=true`, both speech flags false.
- `/nro-status` reported policy ON, 3,000ms visual feedback threshold,
  ambient eligibility, DND ON, and no scheduler/audio implementation.
- `/nro-preview loading-work` and `loading-casual` returned
  `visual_feedback/quiet_progress` (simulated only).
- `/nro-preview event-idle` and `event-busy` returned
  `none/do_not_disturb` (simulated only), as designed.
- No event runtime, inference model change, scheduler or tool invocation
  was observed in this CLI validation.

**E5e-a acceptance achieved for policy/tests/CLI smoke.**
This does **not** validate real first-token timing, a real avatar
event, spoken random conversations, voice interruption, or quality
of any speculative acknowledgement. Those remain separate phases.

### Redacted user .env audit — configuration, not shared in repository

Owner supplied an already-redacted local configuration for private
review. Do **not** commit its contents or reconstruct any secret.
A local audit found 98 assignments for 86 unique variables; some
settings are duplicated, with inconsistent STT beam, TTS backend,
and Piper path. No E5a/NRO flags were present in the supplied file
(the smoke relied on PowerShell overrides). The existing local chat
model was still Qwen 2B, whereas E5d evaluated Qwen 4B and Llama 3B.
Other workload-relevant settings include hybrid embedding search, a
30-minute legacy keep-alive, smart web suggestions, and local verify
autorun; those choices can increase local model residency or
background work depending on the active feature path.

**Configuration recommendation:** produce a private redacted,
single-assignment suggested local .env outside GitHub and validate
relative Piper model paths and actual installed model tags on the
Windows host. Consider `SATOU_RESOURCE_PROFILE=interactive` with
one default Qwen chat model, no E5a or sticky auto-fast, and *manual*
specialist calls; choose lexical retrieval for low-memory sessions
if hybrid embeddings cause switching. This is an opt-in experiment,
not a change to the user's real `.env`.

## Guardrails for upcoming phases

No implicit search/cloud requests, automatic model downloads/unloads,
new background surveillance, fabricated partial answers, or event-driven
tool actions. Keep NRO fully independent from TaskFrame private text.
Spoken interventions must be user-controlled, rate-limited and
cancelable; no guaranteed engagement or emotional profiling.
