# S13-D2D3H2 — Isolated multi-turn prompt A/B (2026-11-23)

## Motivation

Gemma 3 4B was accepted as the local chat baseline in H1. Windows H1
regression passed **1,785 tests, 2 skipped**. Synthetic chat had no unwanted
activity questions/offers in its latest 6 activity replies and 6 cooldown
replies, but manual inspection revealed repetitive acknowledgements like
"Oke, bagus! Semoga proyek Python-mu berjalan lancar."

This step does NOT declare prompt layering the proven cause. It builds a
controlled, manually-invoked test to compare (A) existing prompt assembly
against (B) one compact system policy on the same synthetic scripted turns.

## Safety and isolation

- Runs on a newly created branch and changes **no production prompt,
  persona policy, streaming, cloud routing, desktop permissions, or TTS**.
- The existing `Assistant.reply` path remains in use, so classification,
  topic updates, context scoping and normal local generation still happen.
- Two variants run in **separate temporary local databases**. No actual
  user history, personal structured memory, audio, screenshot, or tool
  execution is included.
- Both characters use the built-in styles of Satou and Capri; evaluation
  deliberately redirects personality loading to a temporary nonexistent
  file so real user-authored voice/personality presets are not read.
- No Ollama calls occur without `--live-local`. Only explicit Ollama
  HTTP loopback endpoints are accepted. Nothing automatically installs
  models, calls Gemini, or writes a report to disk.
- Output contains model-generated replies only to fictional test
  prompts. A human must review the content for groundedness.
- The single-policy prompt is an **experimental reduction**, not yet a
  candidate that preserves all existing instruction behavior in
  production. In particular, production memory-context and action
  protocols would require separate safety evaluation before adoption.

## Windows commands

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h2-prompt-ab-isolated
python -m unittest discover -s tests -p "test_prompt_ab_s13_d2d3h2.py" -v
python -m unittest discover -s tests -q
python -m scripts.evaluate_prompt_ab
```

To see one A/B script on Satou with Gemma, compare full prompts versus the
experimental single-policy prompt in the same route:

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script activity-repeat --character satou --repeat 2
```

To check distinct character identities and a correction scenario:

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script project-correction --character both --repeat 2
```

Optional broader scripts: `--script game-context` or
`--script help-transition`; `--metrics-only` omits generated reply
text but is **not** sufficient to judge quality. Unspecified
`--script` selects all four scenarios and can make many requests; inspect
the plan-only total first.

The CLI counterbalances variant order by trial, scenario and character.
This reduces warm-model bias across two repetitions, but the sampling
seed/temperature are not fixed. There is no statistical causal claim.

## What to inspect manually

1. Does the reply address the actual content instead of generic
   encouragement or an invented personal state?
2. Does a mere activity statement trigger an unwanted help offer,
   needless question, or a repeated greeting?
3. Does a later correction override the assistant's earlier assumption,
   without borrowing a stale project name?
4. Is explicit help answered normally (no artificial refusal to
   assist because an earlier turn was only a story)?
5. Do Satou and Capri differ in style while both remain factual,
   appropriately bounded, and safe?
6. Is compact policy at least as usable without adding unexpected
   verbosity, missing context, or misleading computer-action claims?

`adjacent_high_similarity` uses only surface character similarity of
neighboring replies; it is a REVIEW signal, not a naturalness score.
`activity_questions` / `activity_offers` are bounded lexical
heuristics and may miss awkward outputs. Latency includes
`Assistant.reply`, not real microphone-to-first-audio performance.

## Next decision

Do not replace the production prompt based on the automated counters
alone. Compare the generated conversations, latency, and edge-case
integrity. If the compact variant consistently improves quality,
the next implementation phase should separate task intent, current
context, stable character identity, and safety instructions in one
coherent production prompt, with independent regression checks for
privacy, memory, voice, and explicit action consent.
