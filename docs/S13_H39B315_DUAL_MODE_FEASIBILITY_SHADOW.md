# H39-B3.15 — Dual-Mode Feasibility: Fail-Closed Shadow Controller

Branch: feature/s13-h39b315-dual-mode-feasibility-shadow
Base: feature/s13-h39b314-conversation-state-planner

## Why this milestone exists
H39-B3.14 passed the Windows regression (104/104 H39; full 2495 tests with 2 skipped), but gemma3:4b still asked 10 questions during a four-turn game conversation, repeated the boredom greeting, and sometimes invented a calming-game preference. We therefore do NOT delegate mode activation to an LLM.

## Existing architecture review
- The current assistant already has separate backend routing for ordinary chat/fast/cloud and established tool permission boundaries.
- Current settings assistant_enabled and companion_enabled are **feature gates**, not a mutually exclusive mode enum. Treating them as the new selected mode would break existing personality and memory routing. **A distinct active_mode must be introduced in a later milestone.**
- Current satou_chat_model/capri_chat_model are **character model overrides**, not Assistant-vs-Companion assignments. Maintain separate model-selection dimensions.
- Existing personality_runtime_mode switches legacy vs experimental *prompt/sampling* behavior, not Assistant-vs-Companion task autonomy. Do not reuse this field.
- Model output may be wrong even when all contract tests pass. Switching, tool authorization, and claims of completion must be controller-owned.

## Implementation: pure shadow observer, no runtime wiring
- satou/core/mode_switch_shadow.py — pure conservative classifier. Outputs immutable ShadowDecision with stay / propose_switch / confirm; permission_granted is always False. It DOES NOT mutate mode, swap model, authorize/execute tools, or emit transition speech.
- satou/evaluation/mode_switch_feasibility_h39.py — 30 human-labeled synthetic cases. Covers ordinary discussion, technical chat, explicit mode requests, explicit application-opening requests, sensitive operations, active task lock, manual policy, quoted instructions and mixed requests.
- scripts/evaluate_mode_switch_h39.py — offline-only CLI for exact dataset review. No Ollama call or persistent reports by default.
- tests/test_h39b315_dual_mode_shadow.py — classifier, safety and regression checks.

The deliberately tiny vocabulary of explicit requests favors **false negatives** to avoid false positive switches. A nonmatching phrase is STAY, not LLM-imagined intent. Tool instructions produce a proposed mode only; existing tool consent gates still govern execution.

## Windows audit
Run from repo root:
~~~powershell
git fetch origin
git switch feature/s13-h39b315-dual-mode-feasibility-shadow
git pull --ff-only origin feature/s13-h39b315-dual-mode-feasibility-shadow

python -m unittest discover -s tests -p "test_h39b315*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m scripts.evaluate_mode_switch_h39 --details
~~~

## Go / no-go
Passing synthetic tests permits **only** a subsequent Shadow Mode expansion, NOT automatic switching. Shadow must eventually be exercised against a diverse, independently labeled corpus of actual user phrasing and STT errors, with zero tool-permission leaks and very low false positive switches. Negative evidence is as important as positive evidence; include colloquial phrases, compound/multi-intent requests, quoted commands, character switching, ambiguous polite requests and active tools.

Until then keep the production mode unchanged. Next steps after test: add opt-in diagnostic hooks at a single pre-tool entrypoint, add model-loading benchmarks, and implement manual mode selection with distinct mode state. Do not announce successful tool actions before receipts and do not make the assistant speak a model-generated transition until the transition event is validated by the controller.

## Architectural decision
**Conditional GO** for a mode controller as an independent subsystem, **NO-GO for LLM-driven autonomous model switching today.** The branch is deliberately detached from production, so a failed classifier cannot affect users.
