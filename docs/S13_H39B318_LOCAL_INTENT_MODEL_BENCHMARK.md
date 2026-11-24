# H39-B3.18 — Local Intent Model Benchmark (Shadow-Only)

Branch: feature/s13-h39b318-local-intent-model-benchmark
Base: feature/s13-h39b317-shadow-intent-triage

## Incoming Windows evidence
- H39-B3.17 targeted 8/8, full H39 124/124, H21 full 2515 tests (2 skipped) pass.
- Baseline with triage: 30/31 correct; 1 needless confirm for an already active mode.
- Challenge with triage: 26/34 exact, 0 false switches, 8 missed switches, all 10 expected confirmations detected, 0 unnecessary confirmations, 0 permission leaks.
- The 8 remaining misses are direct colloquial action/mode requests that triage marks CONFIRM rather than PROPOSE_SWITCH. This is an intentional non-escalation limit, not evidence of effective automatic switching.

## Architectural decision
Maintain two separate dimensions: (1) the runtime's current active mode, eventually a dedicated field; and (2) the character's identity. Avoid reusing assistant_enabled / companion_enabled feature gates, satou_chat_model / capri_chat_model character overrides, or personality_runtime_mode legacy-vs-experiment sampling switches.

Before implementing mode switching, compare local model semantic intent proposals *against an independent rule baseline* on the 34-case challenge. Never allow the model's output to change real mode or grant tool rights.

## Implementation
- satou/evaluation/mode_intent_model_h39.py validates constrained JSON classifications and maintains the actual **gated_decision as baseline**, regardless of the model prediction.
- scripts/evaluate_local_mode_intent_h39.py requires explicit --live-local, uses the existing ReviewOllama loopback-only provider, verifies models installed locally, sends synthetic messages only, and reports false_switch / missed_switch / invalid outputs / novel switch proposals and latency.
- Tests use a fake provider with no network. Production routing and permissions remain untouched.
- Note: a high correct score on synthetic cases is not real-world proof; a newly proposed switch can still be unsafe. The benchmark is never connected to a live user's conversation.

## Windows validation
~~~powershell
git fetch origin
git switch feature/s13-h39b318-local-intent-model-benchmark
git pull --ff-only origin feature/s13-h39b318-local-intent-model-benchmark

python -m unittest discover -s tests -p "test_h39b318*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

# Safe offline preview
python -m scripts.evaluate_local_mode_intent_h39

# First 12 independent challenge cases, two installed local models
python -m scripts.evaluate_local_mode_intent_h39 --live-local --model gemma3:4b --model Qwen3:4b-instruct --limit 12 --details

# Full 34 challenge cases after short comparison
python -m scripts.evaluate_local_mode_intent_h39 --live-local --model gemma3:4b --model Qwen3:4b-instruct --limit 34 --details
~~~

## Evaluation criteria
Inspect raw false_switchs and in particular negations, hypothetical commands, quoted requests, and sensitive tool instructions. Check valid JSON, target consistency, ambiguity handling, latency, STT-like typos, and model-to-model variation.

**Current status:** model evaluation exists but must be executed locally to determine whether any candidate is useful. No approval for auto mode changes or model-switching dialogue.
