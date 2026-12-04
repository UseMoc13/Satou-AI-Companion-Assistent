# S13-D2D3H1 — Gemma 3 4B chat baseline and isolated latency audit

## Decision and scope (2026-11-23)

The project owner selected `gemma3:4b` as the new **local chat** model.
Previous synthetic tests showed 1/24 unwanted questions, 0/24 unwanted
help offers, and 0/6 cooldown questions for this model (across tested
activity cases). These are observed heuristic counts, **not** a validated
real-conversation success rate. SEA-LION remained a useful comparison.

This stage intentionally changes only the chat model **default** and
observability of the already-isolated dialogue evaluator. It does not
modify prompts, the conversation intent policy, memory semantics,
streaming TTS, character profiles, fast/vision/embedding models, cloud
permissions, or computer-control permissions. Shadow retry remains a
manual evaluation experiment and never replaces actual model replies.

## Configuration precedence on Windows

`satou/settings.py` and `.env.example` now use
`SATOU_MODEL_CHAT=gemma3:4b` as their baseline. Existing `.env`
files are Git-ignored and **are not automatically changed by git pull**.
Explicit process-level environment variables override values in
`.env`.

In the project root:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h1-gemma-baseline-latency
# Or: git switch feature/s13-d2d3h1-gemma-baseline-latency
# Edit existing .env: set SATOU_MODEL_CHAT=gemma3:4b
Get-ChildItem Env:SATOU_MODEL_CHAT -ErrorAction SilentlyContinue
python -c "from satou.settings import Settings; s=Settings(); print('chat=',s.chat_model,'fast=',s.fast_model,'ctx=',s.num_ctx)"
ollama list
```

If a stale PowerShell environment variable exists, remove it for the
current shell with `Remove-Item Env:SATOU_MODEL_CHAT`, then restart the
Satou process. Do not overwrite the entire `.env`, since it can contain
unrelated local preferences and secrets.

## Offline regression

```powershell
python -m unittest discover -s tests -p "test_gemma_baseline_latency_s13_d2d3h1.py" -v
python -m unittest discover -s tests -q
```

The new tests mock model generation and the clock. They never call real
Ollama and do not read, rewrite, or purge the user's conversation database.

## Optional live-local latency and dialogue benchmark

The evaluator uses `Settings().chat_model` by default; `--model`
still overrides it. All benchmark messages and topic history are
synthetic in temporary sandboxes, even when `--live-local` is used.

```powershell
python -m scripts.evaluate_natural_dialogue --live-local --model "gemma3:4b" --case project-gentle --case help-request-no-nudge --case coding-gentle --cooldown --repeat 3 --latency
```

For a comparison under similar computer load:

```powershell
python -m scripts.evaluate_natural_dialogue --live-local --model "aisingapore/Gemma-SEA-LION-v4-4B-VL:q4_k_m" --case project-gentle --case help-request-no-nudge --case coding-gentle --cooldown --repeat 3 --latency
ollama ps
```

`--latency` reports wall-clock milliseconds for the original
`Assistant.reply` call, a separate optional shadow candidate generation
(if `--shadow-retry` is also supplied), and individual cooldown calls.
The output reports medians and sample sizes. These values include local
routing/auxiliary processing and Ollama generation but **do not** measure
end-to-end microphone, STT, streaming token-to-audio, playback, or avatar.
CPU/GPU offload, cold vs warm model state, token count and system load
can dominate small-sample results. The earlier `ollama ps` observations
of 54%/46% CPU/GPU for both Gemma models are placement figures, not CPU
or GPU utilization percentages.

For production acceptance, separately run the actual desktop program
and manually check Satou and Capri chat, voice playback, cancellation,
active character identity, recent-memory corrections, and recovery
after a new session. Do not enable automatic retry without isolated
speech latency, semantic quality and cancellation testing.

## Next decision

If the Gemma runtime passes Windows regression and real conversation
tests, the next phase is a controlled **single-policy vs current-prompt**
dialogue experiment, using held-out multi-turn scripts and manual review
for relevance, repetitiveness and groundedness. Avoid adding new regex
filters merely to win the existing synthetic benchmark.
