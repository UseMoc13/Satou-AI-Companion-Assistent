# H39-B3.6 — social response calibration (opt-in candidate)

Branch: `feature/s13-h39b36-social-response-calibration`  
Base: `feature/s13-h39b35-selective-dialogue-context`  
Status: committed; owner Windows/live-local acceptance pending.

## Observed H39-B3.5 owner result
- 6/6 narrow H39-B3.5 unit tests and 54/54 H39 tests passed. 11/11 S13 character tests passed, as did H21 full/deep (2445 tests, 2 skipped).
- Connected four-turn `--dialogue-followup --compare-runtime` showed Capri accurately referring to the previously recommended Cyberpunk 2077 in the reason follow-up.
- Experiment in that single run was shorter and faster (median 17 versus 36 words; 2303 versus 6622 ms), but **3 of 4 experiment replies began with 'Wah'**, versus 1/4 legacy.
- This does not prove general quality improvement.

## Narrow code change
Add short per-intent **advisory** guidance to the existing social hint, which is used in local text and streaming voice:
- For plain greetings: avoid injecting presumed game activity/emotions or scripted questions.
- For plain boredom statements: respond warmly without automatic multiple questions or the repetitive 'Wah' opener.
- For explicit game-recommendation questions: one grounded game, one concise rationale, no list.
- For the exact game choice follow-up: use the previous game reference when available and do not claim first-hand game-playing experience.

The cue is gated by the already-established experimental social runtime. It is neither a text postprocessor nor a permission/intent router. Existing `scoped_social_history`, personality style, factual grounding, tool permissions, storage and legacy behavior remain unchanged.

## Windows commands
```powershell
git fetch origin
git switch feature/s13-h39b36-social-response-calibration
git pull --ff-only origin feature/s13-h39b36-social-response-calibration

python -m unittest discover -s tests -p "test_h39b36*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation-owner --compare-runtime
```

For the normal voice path, leave `SATOU_PERSONALITY_RUNTIME=experiment` in your .env and run `python main.py --voice --avatar --character capri`.

## Acceptance and limitations
- Run repeated local A/B, rather than judging from one sample. Compare count of repeated 'Wah' openers, hallucinated self-activity, unnecessary questions and continuation of the selected game.
- If repeating 'Wah' persists, do not keep adding overlapping system prompts; investigate character presets, prompt placement, model sampling and alternate model capabilities.
- The response remains model-generated, not hard-coded or filtered after streaming. No claim that the phrasing is already improved until Windows evidence confirms it.
- The synthetic benchmark never reads saved private memory or custom style, and does not verify TTS/avatar output.
