# H39-B3.5 — Selective Dialogue Context (experimental)

**Branch:** `feature/s13-h39b35-selective-dialogue-context`  
**Base:** `feature/s13-h39b34-social-history-scoping`  
**Status:** committed implementation candidate, owner Windows tests pending.

## Motivation
H39-B3.4 technical tests passed (H39: 48/48, H21 full: 2439 tests with 2 skipped). The H39-B3.3 synthetic rerun still produced repeated "Wah" openings and Cyberpunk 2077 responses, particularly in stale-context tests. Excluding *all* previous assistant messages protects from repeating old false statements but can break natural reference questions like "Kenapa kamu memilih game itu?" There is insufficient evidence to declare a permanent quality improvement yet.

## Model-view-only change
- Keep at most four recent user utterances in the experimental social model history.
- If and only if the user asks "Kenapa kamu memilih game itu?" or "Kenapa kamu menyarankan game itu?" (with optional punctuation/case), consider **only** the immediately preceding assistant reply.
- Include that reply only when it is concise (<=240 characters), single-line, has a recognizable game reference, and has no obvious risky internal activity, storage, screen, file, or URL claim. This is a conservative heuristic, not a verifier.
- Keep it as an assistant role turn *for conversational reference only*. Prior assistant statements are **not evidence of facts**. Retain all real history and local memory as-is.
- Explicit technical, tool, cloud, privacy, legacy and non-social routes are unchanged. No character style, fact or storage mutation occurs.

**Limitation:** This deliberately narrow initial design will not recover every valid previous reference, and lexical filtering is not sufficient to prove a previous statement is true. The assistant can still produce generic responses or lose nuance. Before wider rollout, test references to varied game titles and corrections such as "Bukan itu maksudku", and ensure it never asserts unverified actions.

## Windows acceptance

```powershell
git fetch origin
git switch feature/s13-h39b35-selective-dialogue-context
git pull --ff-only origin feature/s13-h39b35-selective-dialogue-context

python -m unittest discover -s tests -p "test_h39b35*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

# Four-turn connected local model comparison, using synthetic temporary data:
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime

# Existing stale/recent/fresh synthetic stream parity:
python -m scripts.evaluate_h39b33_context --live-local --model gemma3:4b
```

Optional real voice check after setting `SATOU_PERSONALITY_RUNTIME=experiment` in .env:

```powershell
python main.py --voice --avatar --character capri
```

Try:
1. "Halo."
2. "Aku lagi bosan."
3. "Game apa yang seru?"
4. "Kenapa kamu memilih game itu?"

A good result connects the last answer to the game actually recommended, does not hallucinate an action, and stays conversational. Also try "Apa sesuatu yang menarik?" after a boredom statement; the new narrow context should not push old assistant replies into unrelated social turns. Repeat at least twice, because a single benchmark isn't a quality guarantee. Review the voice/avatar output separately; the CLI does not prove GUI or TTS parity.

Do not delete or reset the original saved Capri history for this experiment.
