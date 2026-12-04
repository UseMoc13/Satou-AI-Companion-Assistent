# H39-B3.2 — isolate social-quality regression before editing personality

**Branch:** `feature/s13-h39b32-social-quality-diagnostics`
**Base:** `feature/s13-h39b31-conversation-continuity`

## Observed Windows evidence (owner, 24 Nov 2026)
- H39-B3.1: 5/5; H39: 36/36; S13-C1: 11/11; H21 full/deep: 2427 tests with 2 skipped — all reported pass.
- All four owner voice turns log `response_runtime=personality-first; character=capri; backend=chat`.
- The same desktop voice run restores 12 turns of character history before answering.
- Three responses were effectively identical to prior testing even after the routing repair.
- Therefore **routing is fixed but model-generated naturalness is not proven**. Existing history contamination is a testable hypothesis, not a confirmed cause.

## Narrow diagnostics (no history deletion)
This candidate adds `--conversation-owner` to the existing H39 evaluator. The four inputs are precisely:
1. Halo
2. Kamu sedang apa?
3. Kebetulan aku lagi bosan
4. Apa sesuatu yang menarik?

The evaluator runs each runtime in a fresh synthetic temporary SQLite environment (one connected conversation for each mode). This deliberately DOES NOT load the user's persisted Capri history or custom character personality, and is not expected to replicate those parts of the desktop run.

```powershell
git fetch origin
git switch feature/s13-h39b32-social-quality-diagnostics
git pull --ff-only origin feature/s13-h39b32-social-quality-diagnostics

python -m unittest discover -s tests -p "test_h39b32*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation-owner --compare-runtime
```

## Interpretation
- If fresh synthetic experimental chat is also generic, root cause likely involves prompt behavior/model capability; study actual generated text rather than changing routing.
- If fresh synthetic chat is better but desktop chat stays repetitive, investigate persisted history, custom style and additional voice-only system prompts separately.
- In both cases, compare repeated runs; a single 4-turn sample is insufficient.
- Review internal-activity claims, numbered suggestion lists, repeated openers, questions, contextual relevance and character distinction manually.
- Never claim this diagnostic establishes improvement by itself; it adds a controlled comparison.
- Do not reset real memory or disable a user's saved style to make a test pass.
