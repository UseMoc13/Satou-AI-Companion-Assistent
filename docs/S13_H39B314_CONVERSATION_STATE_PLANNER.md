# H39-B3.14 — Bounded Conversation State Planner

**Base:** H39-B3.13 `feature/s13-h39b313-turn-purpose-control`  
**Branch:** `feature/s13-h39b314-conversation-state-planner`  
**Status:** code committed; Windows test and Ollama A/B pending.

## Evidence / decision
On the owner's Windows test, H39-B3.13 passed 4/4 targeted, 98/98 H39 tests, 11/11 identity tests and H21 FULL (2489 total, 2 skipped). Local gemma3:4b A/B still generated 10 questions in 4 experimental turns vs 6 legacy, despite explicit "one question" prompt. The experimental model also incorrectly inferred that the user wanted something calming; the user had only stated boredom. Experimental median response was 3.48s vs legacy 9.03s in this one run.

This suggests **prompt instructions alone have not reliably corrected social turn-taking**. Avoid another iteration that merely piles on social commands.

## Implementation
`satou/core/conversation_state_planner.py` creates an ephemeral `SocialTurnPlan` for simple social turns, with a `purpose` (`greet`, `acknowledge_boredom`, `explore_game`, `explain_game`, `none`), a narrow `last_choice` observation (`clarification`, `named_choice`, `unknown`), and a suggested `question_budget` (0 or 1).

The planner uses **only the current user prompt and an immediately preceding, short, safe assistant response**. It does not search memory or web, invent preferences, call the local model, persist data, read private screens, decide tool permissions, or rewrite generated text. Named game recognition is deliberately limited; unknown titles are unknown, not proof of "no recommendation".

In the local experimental social gate, `Assistant._social_context_hint` now uses **one planner-produced turn cue** rather than concatenating `social_response_calibration` and `social_reference_guidance`. Existing `social_context_guidance` stays as a bounded continuity cue for other previously supported cases. All legacy, technical, tool and cloud routing continue to use their original paths.

The planner is **advisory**: question_budget is not a hard post-generation limiter; the LLM can still ignore it. This first stage establishes explicit and inspectable planning state without risky output rewriting or network activity.

## Validation on owner's Windows machine
```powershell
git fetch origin
git switch feature/s13-h39b314-conversation-state-planner
git pull --ff-only origin feature/s13-h39b314-conversation-state-planner

python -m unittest discover -s tests -p "test_h39b314*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation-owner --compare-runtime
```

## Acceptance
- Technical regression clean; no change to legacy, cloud, tools or existing consent.
- Boredom turn has a natural acknowledgment without repeated interrogation.
- A game request can receive **one** suggestion or **one** clarification, with incidental small talk permitted.
- A follow-up reason explains the previous game or admits that no game was chosen.
- No fabricated user preference or personal first-hand gaming experience.
- Compare question count, sentence repetition, reference integrity and groundedness across several local A/B runs. If 4B still ignores intent, collect several output samples and benchmark at least one alternative local model **before** adding hard output controls.

The earlier H39-B3.12 dialogue-state evaluator stays diagnostic-only and can be compared to this planner. It is not a truth checker.
