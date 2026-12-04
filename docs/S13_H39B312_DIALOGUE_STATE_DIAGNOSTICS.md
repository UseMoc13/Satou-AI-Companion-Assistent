# H39-B3.12 — Dialogue State Diagnostics

**Base:** H39-B3.11 visible clarification context (Windows: 88/88 H39, 11/11 identity, H21 FULL ok 2479 with 2 skipped).  
**Branch:** `feature/s13-h39b312-dialogue-state-diagnostics`  
**Status:** implemented in GitHub; user Windows tests and live-local benchmark pending.

## Evidence from owner A/B
H39-B3.11 synthetic experiment generated a coherent Stardew Valley reference in both turns, but its response to the *reason* question repeated the suggestion rather than explaining it directly. The four-turn experiment included **10 questions**, versus 4 in legacy; experiment median latency was about 3.36 seconds versus 7.31 seconds for legacy. We should not call this a broad improvement in conversational quality.

## What this milestone adds
`satou/evaluation/dialogue_state_h39.py` is a **diagnostic-only** lightweight state observer, not runtime dialogue policy. It distinguishes:
- `clarification`: prior answer asked a game preference with no recognized game title
- `named_choice`: exactly one recognized game title is present
- `unknown`: cannot confidently classify; never invent a title
- `not_observed`: no prior game-choice turn available

It is deliberately a limited vocabulary for the known synthetic game benchmark. An unfamiliar game is **unknown**, not proof that no game was recommended. The module does not read memory or create new permissions.

For the `--dialogue-followup` A/B benchmark, the script now prints extra fields:
- `choice_state` for game choice and game reason turns
- `dialogue_review` for more than one question in a single game choice response, multiple questions during the reason followup, an invented prior choice after a clarification, or a changed recognized title.
These are review prompts, **not verified factual judgments**, and do not change generated text. Existing `flags` and `evidence_review` remain available.

## Why no automatic answer rewrite?
Rewriting model output while streaming could cause discrepancies between spoken and saved text, suppress a valid creative game title, or disrupt personality. A broader runtime `Conversation State Tracker` should be considered only after independent live-model tests show that a small explicit state contract improves dialogue without brittle hardcoded responses.

## Windows validation
```powershell
git fetch origin
git switch feature/s13-h39b312-dialogue-state-diagnostics
git pull --ff-only origin feature/s13-h39b312-dialogue-state-diagnostics

python -m unittest discover -s tests -p "test_h39b312*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
```

Run the last benchmark more than once. Inspect `dialogue_review` and `choice_state` together with response text; do not interpret a blank flag as evidence that a response is correct. A natural clarifying question should be acceptable, but the model should not subsequently invent an earlier selection. A named recommendation should lead to an explanation of that same title and ideally **no unnecessary extra questions**.

Next decision point after this diagnostic phase: either introduce a **small per-session runtime dialogue state** to tell the model whether it actually recommended a game, or move on to avatar activity state integration. Continue to keep web search and persistent knowledge storage gated behind explicit permissions.
