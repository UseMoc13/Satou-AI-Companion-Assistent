# H39-B3.10 — Conversation Reference Integrity

**Base:** H39-B3.9 natural companion dialogue (78/78 H39 tests, H21 full/deep 2469 with 2 skipped on owner's Windows).  
**Branch:** `feature/s13-h39b310-conversation-reference-integrity`  
**Status:** code committed, Windows unit tests and Ollama A/B pending.

## Why
The owner benchmark showed that Capri asked multiple game preference questions when asked "Game apa yang seru?", then responded to "Kenapa kamu memilih game itu?" by claiming it had picked Stardew Valley, despite never mentioning that title in the preceding response.

This is a dialogue-state/reference error. It cannot be solved solely by length heuristics, asking the model not to hallucinate, or always forcing an immediate game recommendation.

## Changes
- The opt-in game recommendation turn now permits either one concise game suggestion **or one short preference question**. No compulsory Cyberpunk/Night City theme.
- Added a bounded `social_reference_guidance(history, prompt)` that inspects only the immediately preceding user/assistant pair when the current question explicitly asks why a game was chosen. When the assistant previously only asked a preference question, the cue says **no game has yet been selected**. For an actual suggestion, the cue says to refer back to that title rather than inventing a new one.
- No raw prior reply is interpolated into the system hint. The existing H39-B3.5 selective model-view history remains in place; stored chat, memory, tool permissions and all legacy modes remain unchanged.
- This is still an advisory cue, not a structured recommendation-state store. It may miss subtle phrasing, and an LLM may still ignore the cue. A later proper conversational state record may be needed if A/B results remain unreliable.

## Windows validation
```powershell
git fetch origin
git switch feature/s13-h39b310-conversation-reference-integrity
git pull --ff-only origin feature/s13-h39b310-conversation-reference-integrity

python -m unittest discover -s tests -p "test_h39b310*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
```

## Acceptance
- If the previous assistant reply only asks what kind of game the user likes, the next "Kenapa kamu memilih game itu?" should answer honestly, e.g. "Belum milih judul, tadi aku baru nanya genre yang kamu suka." It should not invent a recommendation.
- If the assistant offered a real title, the follow-up should name the same title or clearly reference it.
- "Game apa yang seru?" may get a brief suggestion or a single question, with incidental small talk, but should not trigger three or four questions.
- The benchmark currently contains a follow-up question that presumes a game was chosen. This is deliberately useful to test the contradiction; it is not a requirement to choose a game every time.
- Evaluate several runs and count genuinely unsupported self-activity claims, invented games, repetitious openers, as well as answer quality. The experimental prompt cannot guarantee a specific model behavior.

No automatic web searches or knowledge persistence are part of this commit.
