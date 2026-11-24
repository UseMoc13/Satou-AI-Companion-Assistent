# H39-B3.13 — Distinct Turn Purpose Control (experimental)

Branch: `feature/s13-h39b313-turn-purpose-control`  
Base: `feature/s13-h39b312-dialogue-state-diagnostics`  
Status: changes committed; Windows unit/full regressions and Ollama live A/B pending.

## Observed evidence
The owner's H39-B3.12 local benchmark passes all unit tests (94/94 H39, 2485 full with 2 skipped), but the experiment asked **9 questions in 4 turns** versus 3 in legacy. It repeatedly re-acknowledged boredom and re-offered Stardew Valley instead of answering the direct "Kenapa kamu memilih game itu?" question. The new dialogue flags correctly called out multiple questions in both game choice and game reason. Experiment median latency was 3.68s vs legacy 9.38s for this single synthetic run.

## Implementation
Instead of adding another blanket system prompt layer, H39-B3.13 *replaces* three existing narrow per-turn social calibration strings. These are advisory and only active under the existing local experimental social gate:
- **Boredom:** acknowledge naturally; no automatic follow-up question or activities menu.
- **Game choice:** either offer one game or ask one relevant preference question, not both together.
- **Game reason follow-up:** treat it as continuation; explain the actual previous choice, or acknowledge none was given. Do not restart the conversation, offer the same game again as if new, or force a closing question.

This has **not** introduced a persistent conversation state store, an output rewrite, a response-blocking policy, a new tool, or any extra web search. Memory / old history visibility and the existing game reference guidance remain unchanged. Previous calibration tests were updated to assert the changed *semantics* and 4 focused tests were added.

## Validation on Windows
```powershell
git fetch origin
git switch feature/s13-h39b313-turn-purpose-control
git pull --ff-only origin feature/s13-h39b313-turn-purpose-control

python -m unittest discover -s tests -p "test_h39b313*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
```

## Acceptance: quality, not just syntax
- The user can ask "Game apa yang seru?" and get one grounded game suggestion **or** a single preference question.
- The game reason follow-up explains why the previously named game was suggested, with no repeated greeting/boredom intro and ideally no additional question.
- A clarification-only path must not fabricate a previous selection.
- Compare question counts, repetition, reference integrity, grounded facts and naturalness across repeated runs. A unit test of prompt text cannot demonstrate a 4B model obeys instructions.
- If this still fails across multiple live A/B trials, stop prompt tweaking and instead prototype a bounded per-session conversation state planner with explicit observability; consider a second suitable local model as a control before changing major architecture.
