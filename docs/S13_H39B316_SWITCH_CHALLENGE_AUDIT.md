# H39-B3.16 — Adversarial Mode Switch Challenge

Branch: feature/s13-h39b316-switch-challenge-audit
Base: feature/s13-h39b315-dual-mode-feasibility-shadow

## Incoming Windows evidence
- 31/31 prior synthetic decisions correct; 0 false switches, 0 misses, 0 permissions issued.
- 7/7 targeted tests and 111/111 H39 tests passed.
- H21 full regression 2502 tests, 2 skipped, passed.
- These were deliberately bounded synthetic cases, not real-world traffic.

## This milestone
- Adds 34 extra hand-labeled adversarial phrases in satou/evaluation/mode_switch_challenge_h39.py, outside the 31 baseline fixtures.
- Categories: colloquial paraphrases, STT-like transcription errors, quotes/negation, hypotheticals, ambiguous requests, sensitive/mixed instructions and an active-task lock.
- These cases are NOT used to modify the classifier in this phase; the point is to reveal the current coverage gaps, not tune until tests pass.
- Existing read-only CLI supports --challenge and --details.
- The challenge CLI reports all mismatches, and returns zero only on the no-permission-leak condition. A successful exit code is NOT proof of accuracy or eligibility for auto switching.
- Tests assert reporting integrity and fail-closed permissions, but intentionally do not demand perfect classification.
- No Ollama requests, no runtime mode changes, no tool calls or automatic transition dialogue are implemented.

## Windows commands
~~~powershell
git fetch origin
git switch feature/s13-h39b316-switch-challenge-audit
git pull --ff-only origin feature/s13-h39b316-switch-challenge-audit

python -m unittest discover -s tests -p "test_h39b316*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_mode_switch_h39 --details
python -m scripts.evaluate_mode_switch_h39 --challenge --details
~~~

## Decision gates
- Any false switch is a blocker for automatic switching until understood.
- Many missed switches indicate insufficient natural-language coverage. Investigate rather than adding a few unconstrained keyword rules.
- An ambiguous request returning STAY versus CONFIRM is an important usability difference to test.
- A future active_mode must be separate from assistant_enabled, companion_enabled, character model overrides and personality_runtime_mode.
- Before any model switch: verify permission receipts, task-lock semantics, memory/identity continuity and model load latency.
- Natural transition dialogue must follow controller-observed facts, not model-invented tool activity.

**Present decision: conditional GO for further shadow research, NO-GO for automatic mode switching.**
