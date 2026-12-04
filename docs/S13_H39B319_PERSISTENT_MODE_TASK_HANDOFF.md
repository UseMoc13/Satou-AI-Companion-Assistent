# H39-B3.19 — Persistent Interaction Mode + Temporary Task Handoff

## Evidence driving this architectural revision

Windows B3.18 results: 131/131 H39 unit tests passed, full H21 2522 tests (2 skipped), but independent **local LLM intent classification** was weak on the 34 synthetic challenge utterances:

| Model | Exact | False switches | Missed switches | Invalid JSON | Median |
|---|---:|---:|---:|---:|---:|
| gemma3:4b | 16/34 | 1 | 12 | 8 | 1412.3ms |
| Qwen3:4b-instruct | 17/34 | 1 | 7 | 2 | 728.5ms |

Both produced unsafe proposed mode changes during an active task. The previous shadow gate prevented execution, but this does NOT validate automatic mode changes.

## Revised architecture

Do NOT route every sentence to a new interaction mode.

1. **Persistent interaction mode**: companion/assistant is a user-facing style/workspace, stored separately from character identity and tool authorization.
2. **Temporary task**: an explicitly validated task can run under the current mode without a permanent model or mode change. The task subsystem owns authorization and actual execution.
3. **Character identity**: Satou/Capri remains orthogonal to mode.
4. **Model allocation**: per-mode models are optional implementation details; keep same model if a task does not need a different capability.
5. **Transition dialogue**: speak only when a verified state transition occurs. Task handoff has different status messages from a mode switch.

## What B3.19 implements

- satou/core/interaction_mode_state_h39.py: immutable pure state machine, with explicit mode-selection events, pending-task tracking, active-task lock, and closure only after matching verified runtime receipts.
- tests/test_h39b319_interaction_mode_state.py: tests of state continuity, task handoff, fail/abort, mismatched receipt, overlapping task rejection, and no tool authorization.
- No actual app mode is changed, no LLM loaded, no file/screen accessed, no tool executed, no memory written, and no TTS emitted.
- It deliberately does **not** accept a free-form model command as a mode event. Source labels are only valid when the future production adapter can authenticate their origin. Passing the string 'user_explicit' from untrusted LLM output would be a security bug.

## Next acceptance gates

1. Verify tests run on Windows.
2. Add a production-facing adapter only after verifying entry points and trust provenance; do not bypass original tool permissions or conflate legacy feature toggles with active_mode.
3. Evaluate the actual duration and RAM/VRAM cost of loading/switching each candidate model.
4. Evaluate multi-turn modes on real user-approved transcripts, with sensitive text redacted.
5. Add explicit Manual and Shadow settings; default production unchanged.
6. Consider automatic mode switching only after repeated out-of-sample evaluations demonstrate sufficiently low false-switch and annoyance rates.

## Windows commands

~~~powershell
git fetch origin
git switch feature/s13-h39b319-persistent-mode-task-handoff
git pull --ff-only origin feature/s13-h39b319-persistent-mode-task-handoff

python -m unittest discover -s tests -p "test_h39b319*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

**GO**: standalone persistent-mode/temporary-task state machine as a feasible safety-oriented architecture.

**NO-GO**: automatic LLM-driven switching or unattended tool execution based on model intent proposals.
