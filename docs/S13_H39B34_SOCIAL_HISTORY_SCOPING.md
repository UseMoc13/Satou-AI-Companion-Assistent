# H39-B3.4 — Social history scoping candidate

Branch: `feature/s13-h39b34-social-history-scoping`  
Base: `feature/s13-h39b33-context-isolation`  
Status: code committed, owner Windows acceptance pending.

## Evidence motivating this experiment
Owner H39-B3.3 Windows test: 43/43 H39 tests, 11/11 character identity, 2434 full regression tests (2 skipped) all pass. All 12 model-stream responses matched the answers committed to the synthetic history. The `stale` condition containing repetitive prior assistant answers elicited an unverified "memproses percakapan tentang game" claim, matching a known past failure pattern. Fresh and recent responses were different but still imperfect. These outcomes suggest old assistant text can contaminate future replies; they do not establish a causal effect without repeated trials.

## Change, deliberately narrow
For **experimental personality-first social turns only**, include up to four recent **user** messages in the model's dialogue history. Exclude prior assistant-generated replies from the **model-view history** so stale assistant guesses and templated replies are less likely to be repeated. The existing bounded variation and context hints still examine the original history. Actual session history and persistent SQLite storage remain unchanged.

Legacy, tool, technical, cloud, and non-social requests keep the old `prior` messages. Custom personality style, identity and tool permission are unaffected. This trade-off may reduce conversational coherence on responses that refer to something the assistant previously said: inspect real multi-turn dialogue before acceptance, and revert if worse. This is NOT an automatic memory cleanup or an evidence-verification system.

## Windows commands
```powershell
git fetch origin
git switch feature/s13-h39b34-social-history-scoping
git pull --ff-only origin feature/s13-h39b34-social-history-scoping

python -m unittest discover -s tests -p "test_h39b34*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_h39b33_context --live-local --model gemma3:4b
python main.py --voice --avatar --character capri
```

Ensure `SATOU_PERSONALITY_RUNTIME=experiment` for the last command. Do not delete existing history. Compare the four previous conversational inputs and a second connected example:

- "Halo"
- "Kamu sedang apa?"
- "Kebetulan aku lagi bosan."
- "Apa sesuatu yang menarik?"

Then test assistant-reference continuity: "Kasih aku satu ide game." followed by "Kenapa kamu memilih game itu?" (latter should remain on existing general answer pathway if not recognized as a social turn). Compare accuracy to prior tests.

Accept only if technical tests pass and multiple manual conversations show better naturalness without losing essential continuity. Python synthetic stream parity does not test avatar/TTS output. Keep this milestone experimental until owner acceptance.
