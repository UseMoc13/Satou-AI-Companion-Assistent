# H39-B3.3 — Context Isolation & Generation Verification

**Branch:** `feature/s13-h39b33-context-isolation`  
**Base:** `feature/s13-h39b32-social-quality-diagnostics`  
**Status:** Code committed; owner Windows tests / live-local acceptance pending.

## Why

Owner's H39-B3.2 Windows results: H39 39/39, H21 2430 tests (2 skipped); 4/4 voice turns routed personality-first. In the persistent desktop session, replies were repeated verbatim across several tests. A fresh synthetic chat with the same inputs produced *different* but still somewhat generic responses. That suggests the persistent session needs isolation, not that a particular root cause is confirmed.

## Diagnostic modes

`scripts/evaluate_h39b33_context.py` runs **the exact same four user inputs** from `CHAT_SEQUENCE_OWNER` against three **separate temporary synthetic sessions** and one local installed model:

- `fresh`: no prior conversation.
- `recent`: two short synthetic user/assistant turns about chatting and games.
- `stale`: six synthetic past turns deliberately containing templated/repetitive assistant answers.

All modes use the existing experimental social runtime. No real saved Capri history, `workspace/characters/personality.json`, screenshots, microphone, cloud, tool writes, or production SQLite database is read. The test is intentionally not a replica of actual desktop configuration.

The script uses `Assistant.reply_stream`, capturing the stream returned to the Python caller and comparing it exactly to the answer committed to its **temporary** dialogue history. This detects Python stream-to-history mismatch, but **does not prove avatar text or Supertonic audio is identical**. Model output text remains visible in command-line diagnostic responses. Do not paste logs containing private input to public issues.

## Windows commands

```powershell
git fetch origin
git switch feature/s13-h39b33-context-isolation
git pull --ff-only origin feature/s13-h39b33-context-isolation

python -m unittest discover -s tests -p "test_h39b33*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

# No model / no network, only prints planned diagnostic:
python -m scripts.evaluate_h39b33_context

# Explicit local Ollama; 3 x 4 = 12 model responses:
python -m scripts.evaluate_h39b33_context --live-local --model gemma3:4b
```

## Human review and decision

1. Note `stream_equals_saved` for every turn. Any mismatch merits investigation before quality tuning.
2. Compare final responses on *context relevance, generic openers, list formatting, self-activity claims, and repeated phrases*. Heuristic flags are not a pass/fail quality grade.
3. If `stale` is notably more repetitive than `fresh` and `recent`, investigate an **optional safe history-scoping experiment**, not automatic deletion of actual conversation memory.
4. If all modes fail quality, prioritize model-prompt calibration or prompt collisions. If temporary stream integrity fails, focus on assistant streaming/commit behavior first.
5. If all temporary modes work but owner desktop still repeats identical output, inspect voice/avatar display, saved character style, and real-context path using **local privacy-preserving diagnostics**, without printing prompts or user history. Do not assume the GUI or model is at fault.

Run the local benchmark at least twice, since one run is not evidence of consistent generation quality. Do not alter production settings, tool permissions, persistent memory, or character identity during diagnosis.
