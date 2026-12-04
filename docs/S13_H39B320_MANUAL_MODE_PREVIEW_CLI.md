# H39-B3.20 — Opt-in Manual Mode Preview CLI

Branch: feature/s13-h39b320-manual-mode-preview-cli
Base: feature/s13-h39b319-persistent-mode-task-handoff

## Latest confirmed Windows results
- B3.19 targeted 9/9 tests, full H39 140/140, full H21 2531 (2 skipped): PASS.
- All tests validate isolated state contracts; the model and real application have not been switched yet.

## Safe integration
- New Settings flag: SATOU_INTERACTION_MODE_PREVIEW_ENABLED=false by default.
- Only an explicit typed slash command in CLI is accepted:
  - /mode-preview status
  - /mode-preview assistant
  - /mode-preview companion
- Preview state is kept only on the Assistant instance while it is running, never persisted.
- It does NOT change SATOU_ASSISTANT_ENABLED or SATOU_COMPANION_ENABLED, character identity, Ollama model, prompt, tool routes, memory, permissions, avatar or TTS.
- Manual preview status is therefore NOT evidence that dual-model runtime is functioning.
- Existing permissions and tool routes remain unaffected even when preview displays companion.
- Live transcript auto-switch, tool handoff, model selection and natural transition dialogue remain deliberately out of scope.

## Windows commands
~~~powershell
git fetch origin
git switch feature/s13-h39b320-manual-mode-preview-cli
git pull --ff-only origin feature/s13-h39b320-manual-mode-preview-cli

python -m unittest discover -s tests -p "test_h39b320*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

For an **explicit terminal-only preview** run, set in the current PowerShell session:
~~~powershell
$env:SATOU_INTERACTION_MODE_PREVIEW_ENABLED="true"
python main.py
~~~

Then enter commands at the text prompt:
~~~text
/mode-preview status
/mode-preview assistant
/mode-preview status
/mode-preview companion
/mode-preview status
/exit
~~~

Production default remains unchanged until the flag is explicitly enabled. Restarting resets preview to companion.

## Next steps
1. Observe whether the preview command remains isolated from ordinary chat and existing slash tools.
2. Design an authenticated UI event adapter, independent of LLM-generated strings, to update explicit user-selected modes.
3. Benchmark model load and unload latency, context continuity and hardware memory before adding per-mode model allocation.
4. Keep Auto Switching disabled until independent phrasing, voice and STT tests meet agreed safety/annoyance targets.

**GO** for isolated manual state-preview. **NO-GO** for full automatic mode switching.
