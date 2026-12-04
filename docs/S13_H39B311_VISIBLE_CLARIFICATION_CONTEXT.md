# H39-B3.11 — Visible Clarification Context

**Branch:** `feature/s13-h39b311-visible-clarification-context`  
**Base:** `feature/s13-h39b310-conversation-reference-integrity`  
**Status:** committed; owner Windows regression / local Ollama A/B pending.

## Owner test
H39-B3.10 passed 5/5 new tests, 83/83 H39 tests, 11/11 character tests, and H21 full/deep 2474 tests (2 skipped). Nevertheless the local A/B conversation failed conversational integrity: Capri asked about game genre without selecting a game, then answered "Kenapa kamu memilih game itu?" by claiming to have picked Stardew Valley. Experiment asked 8 questions in four turns vs 5 for legacy; median experimental latency 2.59s vs legacy 6.96s in that one run.

## Root cause and correction
The actual previous assistant reply was **sometimes already included** in model-view history via the generic word "game". Thus absence of history was not a universal explanation. The decisive logic error was a loose suggestion-verb heuristic: previous clarification containing "coba cari game?" was interpreted as though a recommendation had been made because "coba" matched.

The `social_reference_guidance()` classifier now requires a clearly bounded *game preference question without named game title* for the "no recommendation yet" cue. The same classifier is explicitly admitted to `scoped_social_history()` for exact direct game-choice follow-ups; this also preserves a short question such as "Mau yang santai atau action?" which does not literally contain "game".

## Safety / limitations
- Only the immediately preceding assistant utterance is considered; it must remain a short single-line, non-link, non-tool-claim game preference question. No distant assistant text, screen data, cloud access or new tool capability is exposed.
- This is **not** a source of evidence or fact. It is merely conversational continuity. Stored conversation and legacy/technical routes are unaffected.
- A question containing a named game may be ambiguous (e.g. "Mau Stardew Valley?"); it is not automatically classified as only a clarification. More sophisticated dialogue state modeling may be needed.
- The model can still ignore the hint and invent a past recommendation, so Windows live-model validation is required. This patch does not claim to eliminate hallucinations.
- The test fixture's final question intentionally presumes a recommendation was given. The correct answer in a clarification-only path is an acknowledgment that no title was chosen.

## Windows commands
```powershell
git fetch origin
git switch feature/s13-h39b311-visible-clarification-context
git pull --ff-only origin feature/s13-h39b311-visible-clarification-context

python -m unittest discover -s tests -p "test_h39b311*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
```

Review whether Capri (a) refrains from inventing a previous game when it asked a preference question, (b) keeps an actual prior game recommendation consistent when one was made, and (c) avoids escalating one small-talk question into multiple unrelated questions. Repeat the local run more than once; passing unit tests alone only proves code routing, not generated-dialogue quality.
