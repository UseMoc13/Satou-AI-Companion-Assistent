# H39-B3.7 — Grounded social responses (experimental)

**Branch:** `feature/s13-h39b37-grounded-social-responses`  
**Base:** `feature/s13-h39b36-social-response-calibration`  
**Status:** code committed; owner Windows tests / live-local benchmark pending.

## Evidence
The owner confirmed H39-B3.6's repaired test contract: 60/60 H39 tests and H21 full/deep 2451 tests (2 skipped) passed. The preceding local A/B run showed improvement in length and some conversational metrics but also model-generated errors:
- Capri said `Stray` takes place in Night City, mixing game settings.
- Capri claimed to have personally tried `Phantom Liberty`.
- Capri claimed the user previously liked origami without evidence in the isolated conversation.
These represent *observed* failure modes, not exhaustive classes of hallucinations.

## Scope of implementation
1. Strengthen the **existing** compact personality-first base instruction: keep fictional character lore separate from real capabilities, avoid claiming first-hand game experience, do not invent the user's preferences/history, avoid mixing lore across games. This is a single prompt update, not a new multi-stage chain.
2. Add **review-only** indicators to `satou/evaluation/companion_quality_h39.py`:
   - `possible_firsthand_game_experience_claim`
   - `possible_unsupported_user_recall`
   - `possible_cross_game_setting_mix` (a narrowly bounded `Stray` / Night City observation)
3. The flags are lexical, not factual truth judgments. Real supported user recall may still match a flag; tests deliberately do not rewrite or suppress generated text. The system does not invent tool access or claim it verified game knowledge.
4. No new storage, no cloud calls, no app/screen permission changes; legacy or technical routes unchanged. Existing H39-B3.5 selective context and H39-B3.6 calibration remain.

## Windows commands

```powershell
git fetch origin
git switch feature/s13-h39b37-grounded-social-responses
git pull --ff-only origin feature/s13-h39b37-grounded-social-responses

python -m unittest discover -s tests -p "test_h39b37*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation-owner --compare-runtime
```

## Manual acceptance
Check separate criteria, rather than optimizing only for shorter replies:
- When asked what Capri is doing, no fictional device operations or unsupported current game-playing experience.
- When recommending a game, no mixed-up game lore or invented facts. Do **not** treat the new regex flag coverage as a comprehensive game knowledge check.
- When referencing the user, claims are grounded in actual user statements or accessible approved memory; avoid inventing a prior story.
- When asked why it chose a game, the answer refers to its actual preceding suggestion (preserve H39-B3.5).
- Naturalness remains acceptable in Capri and Satou; no new generic disclaimers or repetitive lists.

Repeat A/B at least twice; a single trial cannot prove behavioral improvement. Voice/avatar/TTS should be checked separately. If benchmark reveals recurring factual errors, consider a *separate*, consent-aware evidence workflow (knowledge store / evidence review) rather than piling on more prompt instructions.
