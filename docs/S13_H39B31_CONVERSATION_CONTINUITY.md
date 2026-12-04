# H39-B3.1 — Conversation Continuity (candidate)

Base: `feature/s13-h39b3-personality-runtime`.
Branch: `feature/s13-h39b31-conversation-continuity`.

## Problem addressed
The Windows user trial contained the connected dialogue "halo" -> "kamu sedang apa" -> "kebetulan aku lagi bosan" -> "apa sesuatu yang menarik?". The latter two were not recognized by the original conservative social router. The generic numbered list failed to continue the boredom conversation naturally.

## Implementation
- Extended **narrow** social text matches for exactly these everyday phrasing patterns.
- Added `social_context_guidance` that infers only a closed-form "boredom -> idea" situation from the last 12 in-memory dialogue items, and never interpolates a user's raw words.
- Appended the result to the existing ephemeral social prompt hint. No permanent memory write or tool invocation occurs.
- Kept default `legacy` runtime and custom character styles unchanged.
- Added tests for safe routing, instruction-blocking, privacy, and the disabled legacy path.

## Windows acceptance (not run by assistant)
```powershell
git fetch origin
git switch feature/s13-h39b31-conversation-continuity
git pull --ff-only origin feature/s13-h39b31-conversation-continuity
python -m unittest discover -s tests -p "test_h39b31*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep
```

Use existing `SATOU_PERSONALITY_RUNTIME=experiment` to test actual responses with `python main.py --voice --avatar --character capri`. Compare with `legacy` under the same character, model and short inputs. Manual sequence: halo; kamu sedang apa; kebetulan aku lagi bosan; apa sesuatu yang menarik?

Check: response mentions boredom context and a concrete idea, no unsupported internal work claims, no long generic lists, not too many questions; all four turns use personality-first when experimental mode is enabled; technical/tool requests still use legacy. A successful unit test is **not** evidence that output quality is solved.

## Constraints
This patch is not a personality rewrite or generation tuning. Further H39-B3.2 adjustments should be evidence-led from owner Windows conversation samples and A/B scoring. No local Windows Ollama execution was available in the GitHub connector session.
