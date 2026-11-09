# Satou v5.17-E5e-b — Single-Primary Local Model (Draft)

**2026-11-09 | Opt-in | No automatic model download, provider fallback,
model eviction, new background worker or cloud permission.**

## Motivation

On the owner's 4 GB VRAM / 32 GB RAM Windows laptop, the first
eight-call E5d benchmark observed a repeated Qwen4B load of 0.90s
when used consecutively versus two 8.84s load observations in
alternating requests. That is an indication that avoidable switching
is expensive, but n=2 in each block is *not* enough to establish
stable costs or infer GPU placement.

An architectural mismatch also existed: E5a pins the normal chat
candidate to `qwen3.5:4b-q4_K_M`, but the preexisting voice engine
warmup used `SATOU_MODEL_CHAT` directly (sometimes Qwen2B). Thus a
voice session could preload Qwen2B and then request Qwen4B on the
first normal reply. This is especially undesirable on 4 GB VRAM.

## New behavior (ONLY with SATOU_SINGLE_PRIMARY_ENABLED=true)

- The normal text or streaming **auto-route** always uses the CHAT
  registry candidate, including the previously allowed short creative
  phrases. This avoids automatic model swaps for trivial utterances.
- `!local` explicitly selects CHAT, `!fast` still explicitly selects
  FAST for that one turn, and `/model-pin fast` remains an intentional
  per-TaskFrame/general manual selection.
- `!cloud` retains **all existing cloud permission checks**; the
  primary flag never allows it or retries failed local responses.
- The effective CHAT tag and its selected D3/D2/legacy `keep_alive`
  are now used by **voice startup preload**, matching future local
  direct chat/stream if single-primary is enabled. Existing voice
  warmup behavior remains unchanged when disabled.
- If E5a AND single-primary are both enabled, `SATOU_MODEL_CHAT`
  must exactly equal `qwen3.5:4b-q4_K_M`; otherwise initialization
  **fails before Ollama/Gemini clients or SQLite are opened**.
  This prevents preload/web-chat targeting Qwen2B while E5a routes
  Qwen4B. No model name or key is dynamically rewritten.
- A standalone single-primary opt-in (with E5a OFF) uses the exact
  configured `SATOU_MODEL_CHAT` and `SATOU_MODEL_FAST`.
  It still supports the optional manual FAST override, but has no
  automatic multi-family handoff or E5a metadata collector.
- Diagnostics `/model-status` and `/model-preview TEKS` clearly
  show the selected chat model and the `single_primary_chat` reason;
  these make **zero** model or GPU calls.

**Scope:** direct Satou text and voice chat and voice startup warmup.
User-invoked knowledge extraction, review, external web summarization,
automatic embeddings, and other Ollama clients can still use their
own explicit model settings. In particular `SATOU_MODEL_EMBED`
still names a separate embedding model. Using one primary chat
model does NOT guarantee one Ollama model in all RAM/VRAM at all
times. Neither D3 profiles nor `keep_alive` forcibly unloads other
already resident models.

This feature is orthogonal to E5e-a NRO. It does not emit filler
speech, run random events, or pre-empt Piper/Whisper.

## Recommended conservative evaluation (E5a OFF)

Use the installed local chat model first — no `ollama pull`.
The owner should check the candidate through `ollama list` before
changing `.env`. Example when Qwen4B is ALREADY installed:

```dotenv
SATOU_SINGLE_PRIMARY_ENABLED=true
SATOU_E5_MULTIMODEL_ENABLED=false
SATOU_STICKY_ROUTER_ENABLED=false
SATOU_MODEL_CHAT=qwen3.5:4b-q4_K_M
SATOU_MODEL_FAST=llama3.2:3b
SATOU_RESOURCE_PROFILE=interactive
SATOU_VOICE_WARMUP=true
# D3 interactive takes precedence for direct requests and E5e-b warmup:
# chat keep_alive=120s; manual fast keep_alive=0.
SATOU_OLLAMA_KEEP_ALIVE=120s
SATOU_KNOWLEDGE_RETRIEVAL_MODE=lexical
SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=false
```

For a lighter A/B arm, change only the chat tag to the already
installed `qwen3.5:2b` (E5a OFF), restart Satou and repeat the same
tasks. This is NOT a claim that Qwen4B is always faster: quality,
time-to-first-audio, memory pressure and task completion can differ.

For E5a-specific E5c telemetry experiments, keep the historically
pinned pair AND ensure `SATOU_MODEL_CHAT` is exactly Qwen4B:

```dotenv
SATOU_SINGLE_PRIMARY_ENABLED=true
SATOU_E5_MULTIMODEL_ENABLED=true
SATOU_MODEL_CHAT=qwen3.5:4b-q4_K_M
SATOU_E5_LOCAL_TIMING_ENABLED=true
# Explicit !fast uses installed E5a Llama3B, never auto-fast.
```

E5a's candidate pair has *different* semantics from an independent
user-configured `SATOU_MODEL_FAST`; do not infer their identity from
the names alone. `/model-registry` is a configuration view, not an
Ollama installation check. The original `.env` contains duplicates
and should be backed up and deduplicated locally before experimenting.
Never post API keys, tokens, private hosts, or personal file paths.

## Windows acceptance (no automatic provider calls)

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5eb-single-primary-optimization

python -m unittest discover -s tests -p "test_v517_e5eb_single_primary.py" -v
python -m unittest discover -s tests -v

ollama list
```

The first two commands are fully mocked offline Python tests and
should not load Ollama models. If any fail, stop before running a
live model. To inspect the routing policy without changing the private
`.env`, enable temporary overrides in the current PowerShell only:

```powershell
$env:SATOU_SINGLE_PRIMARY_ENABLED = "true"
$env:SATOU_E5_MULTIMODEL_ENABLED = "false"
$env:SATOU_MODEL_CHAT = "qwen3.5:4b-q4_K_M"
$env:SATOU_MODEL_FAST = "llama3.2:3b"
$env:SATOU_RESOURCE_PROFILE = "interactive"
python main.py
```

In Satou text CLI:

```text
/model-status
/model-preview Buat satu pantun lucu
/resource-profile status
/exit
```

`/model-preview` must show CHAT and reason
`single_primary_chat`, **not** auto FAST. Manual `!fast` is
tested offline; using it with a real local model is an additional
*explicit* user choice and can incur a reload.

If smoke succeeds, user may separately compare voice sessions,
first running with Qwen2B then Qwen4B (E5a OFF for both):
```powershell
ollama ps
python main.py --voice
```
Use the same **non-private, preselected** prompts, alternating test
order between sessions, and collect only numeric timing/usage. Note
TTFA (first audible response), useful-answer latency, correctness
and responsiveness under normal memory pressure. No background
benchmark execution or auto rerun is part of this PR. The E5d
alternating-first second sample remains optional, not yet completed.

Finally, remove temporary env overrides if used:

```powershell
'SATOU_SINGLE_PRIMARY_ENABLED','SATOU_E5_MULTIMODEL_ENABLED',
'SATOU_MODEL_CHAT','SATOU_MODEL_FAST','SATOU_RESOURCE_PROFILE' |
ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
```

## Acceptance checklist

- [ ] Focused E5e-b offline tests pass on Windows
- [ ] Full regression suite passes, including previous E5a/D1/NRO tests
- [ ] Auto short creative utterances no longer switch model when opted in
- [ ] Explicit fast / manual pin / local and cloud permission unchanged
- [ ] Voice preload uses the exact primary chat model and D3/D2 TTL
- [ ] E5a Qwen2B/Qwen4B mismatch fails before opening clients/SQLite
- [ ] Default OFF remains byte-for-byte compatible for routing/warmup
- [ ] Text CLI preview is read-only and reports correct reason
- [ ] Optional A/B model and voice evaluation has real measured results
- [ ] PR stays Draft; no merging without owner approval

This phase implements and tests the **conservative routing policy**,
not an auto model optimizer or completed production-quality evaluation.
The E5e-b latency/quality acceptance gate requires real Windows
comparative results. No stage should be marked fully accepted until then.
