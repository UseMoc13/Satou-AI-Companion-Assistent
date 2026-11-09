# Satou v5.17-E5g-a — Quiet Voice Progress (Draft)

**2026-11-09 | Default OFF | One local terminal status max per voice turn**

This phase implements the *first real, deliberately modest piece*
of Natural Response Orchestration (NRO) in voice mode. It is **not**
spoken filler, natural-language small talk, an avatar, or a proactive
companion event scheduler.

## Baseline that motivates the experiment

The owner captured 15 Qwen3.5 4B resource snapshots during three
voice phases. NVIDIA used memory stayed 2443–2447 MiB (device-wide,
across all processes); peak sampled 37W / 56°C was seen after
asking. No strong evidence warranted forced model eviction or
automatic switching.

A real user-initiated voice turn showed:
- STT **0.78s**, first Ollama token **2.03s**.
- First WAV dispatch **5.30s**, first post-play-request callback
  **6.80s** (**not acoustic onset**).
- LLM completed generation by **5.48s** (50 tokens).
- Piper chunk synth: 1.90s first, 0.18s and 0.10s later.
- WAV playback occupied a cumulative **15.40s** of **22.02s**
  response + TTS duration. Output length and actual spoken
  quality are separate UX concerns, not GPU memory failures.

The new first step is a **quiet foreground progress hint**, not
a competing second model. The status is *not a speed-up*: it
only makes slower wait states observable.

## New opt-in .env setting

```dotenv
SATOU_NRO_LATENCY_MODE=off
SATOU_NRO_FEEDBACK_AFTER_MS=3000
SATOU_NRO_LIVE_VISUAL_ENABLED=false
SATOU_NRO_VOICE_FEEDBACK=false
SATOU_NRO_PROACTIVE_VOICE=false
SATOU_NRO_EVENT_MODE=off
SATOU_NRO_DO_NOT_DISTURB=true
```

A user can temporarily opt into E5g-a without editing private
`.env` by setting **both**
`SATOU_NRO_LATENCY_MODE=silent` and
`SATOU_NRO_LIVE_VISUAL_ENABLED=true` in the voice process
environment. The threshold may be 2000–8000ms. No
`SATOU_NRO_VOICE_FEEDBACK` permission is needed because
**there is never any spoken acknowledgement** in this phase;
enabling that flag separately does not cause E5g-a speech.

`silent`, `adaptive` and `companion` all produce the
**same** restrained terminal visual status in E5g-a.
This is intentional: detecting work vs casual context from
untrusted transcription is not yet consented or reliable.

## Runtime behavior and safety gates

- Only a **user-initiated voice turn** that has cleared
  transcription and confirmation can start the status timer.
- It uses the **existing** `VoiceEngine.run()` main-thread
  keyboard/event-loop poll, with its preexisting 100ms timeout.
  No new timer, event thread, daemon, OS scheduler or LLM is added.
- If no playback-start signal occurs by the configured
  threshold, display **one line max**:
  `[Satou] Menyusun jawaban...` if no LLM token has arrived;
  otherwise `[Satou] Menyiapkan audio jawaban...`.
- A first token is only an opaque **signal**, not copied
  model text; no transcript, personal facts or partial answer
  is stored or spoken by NRO.
- Output status is suppressed when off, before threshold,
  on ESC cancellation, after the first playback-start
  callback, after turn completion, while recording,
  while pending confirmation, or when a new turn supersedes
  an old one. All events carry the matching cancellation
  identity to avoid stale-token and stale-done races.
- The existing streaming producer still does LLM stream +
  Piper chunking; E5g simply observes the **first token**
  via an unbuffered wrapper (only when opted in), preserving
  closure propagation on cancellation.
- The optional status is not a proof of provider health,
  factual answer quality, or actual audible onset.
- No changes to model selection, Ollama `keep_alive`,
  Piper chunk size, microphone activity, camera/screen,
  online consent, file writes or the private `.env`.
- NRO event policy and `/nro-preview` stay **offline dry
  simulations**. Random ambient or spoken companion events
  are explicitly out of scope.

## Windows acceptance — offline tests first

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5g-quiet-voice-progress

python -m unittest discover -s tests -p "test_v517_e5ga_quiet_voice_progress.py" -v
python -m unittest discover -s tests -v
```

**20 new mocked tests** cover explicit double opt-in,
thresholds, no duplicate status, first-token vs audio stage,
ESC, playback-start, stale turn and cancel identity,
pending confirmation, no TTS or random event, stream
generator behavior and non-stream fallback. No new
third-party packages or actual audio are needed for
these tests.

Optional read-only config / no model test via text CLI:

```powershell
$env:SATOU_NRO_LATENCY_MODE="silent"
$env:SATOU_NRO_LIVE_VISUAL_ENABLED="true"
$env:SATOU_NRO_FEEDBACK_AFTER_MS="3000"
$env:SATOU_NRO_VOICE_FEEDBACK="false"
$env:SATOU_NRO_PROACTIVE_VOICE="false"
$env:SATOU_NRO_EVENT_MODE="off"
python main.py
# /nro-status, then /exit (policy preview still no execution).
```

If tests pass, run one *user-initiated* Piper voice turn
without changing model or other settings; temporarily opt
into terminal status (explicit flags above):

```powershell
$env:SATOU_SINGLE_PRIMARY_ENABLED="true"
$env:SATOU_E5_MULTIMODEL_ENABLED="false"
$env:SATOU_RESOURCE_PROFILE="interactive"
$env:SATOU_PIPER_PRIME_ENABLED="false"
$env:SATOU_MODEL_CHAT="qwen3.5:4b-q4_K_M"
$env:SATOU_PROFILE="true"
python main.py --voice
```

Say a non-private short sentence such as asking for the
difference between Python and Java. The extra status may
**not** appear if the playback-start callback arrives before
3 seconds; this is expected. If it appears, it must do so
at most once, without TTS, and go away on ESC/finish (i.e.,
no new status after cancellation, not removal of existing
terminal scrollback). For an intentionally slow period,
try `SATOU_NRO_FEEDBACK_AFTER_MS=2000` in a new voice
session. Do **not** infer an LLM performance improvement from
the status.

To test cancellation manually, trigger an authorized voice
query and press ESC while it is still processing. No new
status should appear after cancellation. Do not send real
personal spoken text in shared logs.

Cleanup the explicit temporary overrides after testing:

```powershell
'SATOU_NRO_LATENCY_MODE','SATOU_NRO_LIVE_VISUAL_ENABLED',
'SATOU_NRO_FEEDBACK_AFTER_MS','SATOU_NRO_VOICE_FEEDBACK',
'SATOU_NRO_PROACTIVE_VOICE','SATOU_NRO_EVENT_MODE',
'SATOU_SINGLE_PRIMARY_ENABLED','SATOU_E5_MULTIMODEL_ENABLED',
'SATOU_RESOURCE_PROFILE','SATOU_PIPER_PRIME_ENABLED',
'SATOU_MODEL_CHAT','SATOU_PROFILE' |
ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
```

## Acceptance and forward roadmap

- [ ] All 20 focused tests pass on Windows.
- [ ] Full repository regression passes (previous 1,602,
      so approximately **1,622** after adding 20).
- [ ] Default-OFF voice path behaves like existing v4.3.
- [ ] One restrained status at most per intentionally delayed
      user turn, without audio, extra LLM, privacy leakage or spam.
- [ ] ESC and playback-start always pre-empt future hints.
- [ ] Same real-world 4B prompt can be compared with flag OFF/ON
      without worsening first-audio time measurably.
- [ ] PR kept Draft, unmerged without user approval.

**Next E5g-b candidate** (only after E5g-a accepted):
investigate first-chunk readiness and pygame mixer/audio start
overhead, then choose any optional caching/reuse optimization
on controlled Windows data. **E5h ambient avatar events and
E5i spoken spontaneous events remain separate opt-in stages.**

This phase deliberately does not pretend the response is already
ready when it is still computing or synthesizing audio.
