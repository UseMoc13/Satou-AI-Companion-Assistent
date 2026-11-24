# H39-B3.17 — Shadow Intent Triage (architecture feasibility)

**Branch:** feature/s13-h39b317-shadow-intent-triage

## Evidence from Windows H39-B3.16
- Targeted tests 5/5, H39 tests 116/116, full H21 2507 (2 skipped): all pass.
- Baseline: 31/31 manually labeled synthetic cases, false_switch=0, missed_switch=0, permission_leak=0.
- Independent adversarial challenge: **20/34 correct; false_switch=0; missed_switch=8; unexpected_stay=6; permission_leak=0**.
- Misses primarily include colloquial tool requests and explicit informal returns to work/small-talk. Additional errors are ambiguous STT, screenshots/permissions, compound instructions and sensitive file access.
- These figures are specific to human-labeled examples, not a population accuracy estimate. No real user data or model robustness has been measured.

## Architectural implication
The first-stage fail-closed classifier is safe on these examples but insufficient as a general natural-language automatic switch detector. Adding more regexes until the challenge passes would optimize for the benchmark and still fail on new phrasing.

## Experimental change
Introduce **a separate, read-only second-stage triage** for messages that the first stage left as STAY:
1. Original classifier proposes `stay`, `confirm` or `propose_switch`.
2. Second-stage triage can only upgrade `stay` to `confirm` (human clarification candidate), never `propose_switch`.
3. It rejects explicit negation, quotes, narrative descriptions, hypotheticals, complex multiline snippets, and manual policy.
4. Neither stage grants tool permissions, changes the actual mode, swaps LLMs, generates dialogue, or invokes tools.
5. Both baseline and challenge are audited without modifying the existing first-stage classifier.

This is **not** a final mode classifier. The triage patterns are an experimental usability probe; over-asking for confirmation is also a failure and is measured as `unexpected_confirm`.

## Windows validation
~~~powershell
git fetch origin
git switch feature/s13-h39b317-shadow-intent-triage
git pull --ff-only origin feature/s13-h39b317-shadow-intent-triage

python -m unittest discover -s tests -p "test_h39b317*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_mode_switch_triage_h39 --baseline --details
python -m scripts.evaluate_mode_switch_triage_h39 --details
~~~

## Decision gate
- Zero `permission_leak` and zero `new_switch` are mandatory architecture invariants.
- Improved clarification coverage with zero or tolerable `unexpected_confirm` is a candidate for further shadow testing, NOT activation.
- If many colloquial direct switches still remain missed (expected), use *explicit manual mode selection* as the reliable base. Evaluate optional local LLM **only as a candidate provider of an untrusted intent proposal**, under strict state/permission validation and independent adversarial evaluation.
- Future design requires distinct `active_mode`, per-mode model settings, task locks, manual override, character/memory continuity, explicit model-loading measurements and factual transition event receipts.

**Recommendation:** pursue modular two-stage intent architecture in shadow research; do not enable automatic mode changes yet.
